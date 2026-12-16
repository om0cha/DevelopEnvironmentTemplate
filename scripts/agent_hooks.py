"""エージェントのハーネス（Claude Code など）から呼ぶ hook。標準ライブラリだけで書く。

使い方（.claude/settings.json から呼ぶ。入力は hook の JSON を標準入力で受け取る）:
    python scripts/agent_hooks.py session-start   # セッション開始時に作業の状況を伝える
    python scripts/agent_hooks.py guard-secrets   # 秘密ファイルの読み書きを止める（PreToolUse）
    python scripts/agent_hooks.py log-skill       # スキルの利用を .logs/skill-usage.jsonl に記録する
    python scripts/agent_hooks.py usage-report    # スキルの利用状況を集計する（mise run skills:usage）

hook は作業を止めないことを優先する。想定外の入力では何もせず終了コード 0 で抜ける
（guard-secrets が拒否するときだけ、拒否の JSON を返す）。
"""

from __future__ import annotations

import io
import json
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent.parent
USAGE_LOG = ROOT / ".logs" / "skill-usage.jsonl"
SKILLS_DIR = ROOT / ".agents" / "skills"
EXEC_PLANS = ROOT / "docs" / "exec-plans" / "active"
MAX_STATUS_LINES = 15

# 秘密の値を置くファイル（ADR-0010）。雛形の *.example は対象外
SECRET_FILE = re.compile(
    r"""(?:^|[\s/\\'"=:<>|;&(])(?:\.env(?:\.(?!example\b)[\w.-]+)?|mise(?:\.[\w-]+)?\.local\.toml)(?=$|[\s'")|;&>])"""
)


def read_input() -> dict[str, Any]:
    try:
        data: object = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): v for k, v in cast("dict[object, Any]", data).items()}


def git(*args: str) -> str:
    try:
        return subprocess.run(
            ["git", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


# ---- session-start ----


def session_context() -> str:
    lines = ["## このリポジトリの現在の状況（SessionStart hook）"]
    branch = git("branch", "--show-current") or "(detached)"
    lines.append(f"- ブランチ: {branch}")

    status = [line for line in git("status", "--short").splitlines() if line]
    if status:
        lines.append(f"- 未コミットの変更: {len(status)} 件")
        lines += [f"  - `{line.strip()}`" for line in status[:MAX_STATUS_LINES]]
        if len(status) > MAX_STATUS_LINES:
            lines.append(f"  - ほか {len(status) - MAX_STATUS_LINES} 件")
    else:
        lines.append("- 未コミットの変更: なし")

    plans = sorted(p for p in EXEC_PLANS.glob("*.md") if p.name != "README.md")
    if plans:
        lines.append("- 進行中の exec-plan（続きの作業ならまず読む）:")
        lines += [f"  - `{p.relative_to(ROOT).as_posix()}`" for p in plans]

    lines.append("- 検査: 区切りごとに `mise run check:fast`、PR の前に `mise run check`")
    return "\n".join(lines)


# ---- guard-secrets ----


def mentions_secret_file(text: str) -> bool:
    return SECRET_FILE.search(text) is not None


def tool_texts(tool_input: object) -> list[str]:
    """ツールの入力から、パスやコマンドとして解釈される文字列を集める。"""
    if not isinstance(tool_input, dict):
        return []
    texts: list[str] = []
    for key in ("file_path", "path", "notebook_path", "command", "pattern", "glob"):
        value = tool_input.get(key)  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
        if isinstance(value, str):
            texts.append(value)
    return texts


def guard_decision(event: dict[str, Any]) -> dict[str, Any] | None:
    texts = tool_texts(event.get("tool_input"))
    if not any(mentions_secret_file(t) for t in texts):
        return None
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": (
                "秘密の値を置くファイル（.env / mise.local.toml）は読み書きしない規約です（AGENTS.md, ADR-0010）。"
                "必要なキーの名前は .env.example を見てください。値が必要なら人に依頼してください。"
            ),
        }
    }


# ---- log-skill ----


def skill_name(event: dict[str, Any]) -> str | None:
    """Skill ツールの呼び出し（PostToolUse）か、/スキル名 の展開（UserPromptExpansion）から名前を取る。"""
    tool_input = event.get("tool_input")
    if isinstance(tool_input, dict):
        for key in ("skill", "name", "command"):
            value = tool_input.get(key)  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
            if isinstance(value, str) and value:
                return value.removeprefix("/")
    for key in ("command_name", "command"):
        value = event.get(key)
        if isinstance(value, str) and value:
            return value.removeprefix("/").split()[0]
    return None


def usage_record(event: dict[str, Any], now: datetime) -> dict[str, str] | None:
    name = skill_name(event)
    if name is None:
        return None
    return {
        "ts": now.isoformat(timespec="seconds"),
        "harness": "claude",
        "event": str(event.get("hook_event_name", "")),
        "skill": name,
        "session": str(event.get("session_id", "")),
    }


def append_usage(record: dict[str, str]) -> None:
    USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with USAGE_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


# ---- usage-report ----


def load_usage(path: Path, since: datetime) -> Counter[str]:
    counts: Counter[str] = Counter()
    if not path.is_file():
        return counts
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rec: object = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(rec, dict):
            continue
        ts, skill = rec.get("ts"), rec.get("skill")  # pyright: ignore[reportUnknownMemberType, reportUnknownVariableType]
        if not isinstance(ts, str) or not isinstance(skill, str):
            continue
        try:
            when = datetime.fromisoformat(ts)
        except ValueError:
            continue
        if when >= since:
            counts[skill] += 1
    return counts


def defined_skills() -> list[str]:
    return sorted(p.parent.name for p in SKILLS_DIR.glob("*/SKILL.md"))


def usage_report(days: int, now: datetime) -> str:
    counts = load_usage(USAGE_LOG, now - timedelta(days=days))
    skills = defined_skills()
    lines = [f"スキルの利用回数（直近 {days} 日, {USAGE_LOG.relative_to(ROOT).as_posix()}）"]
    for name in skills:
        lines.append(f"  {counts.get(name, 0):>5}  {name}")
    unused = [s for s in skills if counts.get(s, 0) == 0]
    if unused:
        lines.append(f"使われていないスキル: {', '.join(unused)}（統合・削除の候補）")
    others = sorted(set(counts) - set(skills))
    if others:
        lines.append(f"このリポジトリ以外のスキル: {', '.join(others)}")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    args = list(sys.argv[1:] if argv is None else argv)
    command = args[0] if args else ""
    now = datetime.now(UTC)

    if command == "session-start":
        print(session_context())
    elif command == "guard-secrets":
        decision = guard_decision(read_input())
        if decision is not None:
            print(json.dumps(decision, ensure_ascii=False))
    elif command == "log-skill":
        record = usage_record(read_input(), now)
        if record is not None:
            append_usage(record)
    elif command == "usage-report":
        days = int(args[1]) if len(args) > 1 and args[1].isdigit() else 90
        print(usage_report(days, now))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
