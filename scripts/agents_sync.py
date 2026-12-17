"""エージェント層の同期と検査。`mise run agents:sync` と `mise run check` から呼ぶ（ADR-0006, ADR-0012）。

    python scripts/agents_sync.py          # .agents/skills/ を .claude/skills/ へ複製し、policy.toml を書き出す
    python scripts/agents_sync.py --check  # 複製が最新か、スキルと AGENTS.md が規約どおりかを検査する

symlink は Windows で開発者モードが要るため使わず、ファイルを複製する。
evals/ は評価用なので Claude 側へは複製しない。標準ライブラリだけで書く。
"""

from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import cast

import agent_policy

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / ".agents" / "skills"
TARGET = ROOT / ".claude" / "skills"
AGENTS_MD = ROOT / "AGENTS.md"
CLAUDE_MD = ROOT / "CLAUDE.md"
AGENTS_MD_MAX_LINES = 120
SKIP_DIRS = {"evals", "__pycache__"}
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def skill_files(base: Path) -> dict[str, bytes]:
    """スキルのファイルを `<スキル>/<相対パス>` → 内容 で集める（evals/ を除く）。"""
    files: dict[str, bytes] = {}
    if not base.is_dir():
        return files
    for path in sorted(base.rglob("*")):
        rel = path.relative_to(base)
        if path.is_file() and not SKIP_DIRS.intersection(rel.parts):
            files[rel.as_posix()] = path.read_bytes()
    return files


def frontmatter(text: str) -> dict[str, str]:
    """SKILL.md 先頭の YAML から `key: value` の 1 行項目だけを読む（PyYAML に頼らない）。"""
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    if end < 0:
        return {}
    fields: dict[str, str] = {}
    for line in text[4:end].splitlines():
        key, sep, value = line.partition(":")
        if sep and not line.startswith((" ", "\t")):
            fields[key.strip()] = value.strip()
    return fields


def check_skill(skill_dir: Path) -> list[str]:
    name = skill_dir.name
    problems: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return [f"{name}: SKILL.md がない"]
    meta = frontmatter(skill_md.read_text(encoding="utf-8"))
    if not NAME.match(name):
        problems.append(f"{name}: ディレクトリ名は英小文字・数字・ハイフンだけにする")
    if meta.get("name") != name:
        problems.append(
            f"{name}: frontmatter の name がディレクトリ名と違う（{meta.get('name')!r}）"
        )
    if not meta.get("description"):
        problems.append(f"{name}: frontmatter に description がない（いつ使うかを書く）")

    evals = skill_dir / "evals" / "evals.json"
    if not evals.is_file():
        problems.append(f"{name}: evals/evals.json がない（mise run skills:eval の入力）")
        return problems
    try:
        data: object = json.loads(evals.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return [*problems, f"{name}: evals/evals.json が JSON として読めない（{e}）"]
    root = cast("dict[str, object]", data) if isinstance(data, dict) else {}
    cases = root.get("cases")
    if not isinstance(cases, list) or not cases:
        return [*problems, f"{name}: evals.json に cases が 1 つもない"]
    for i, case in enumerate(cast("list[object]", cases)):
        label = f"{name}: cases[{i}]"
        if not isinstance(case, dict):
            problems.append(f"{label} がオブジェクトでない")
            continue
        fields = cast("dict[str, object]", case)
        if not isinstance(fields.get("id"), str) or not isinstance(fields.get("prompt"), str):
            problems.append(f"{label} に id か prompt がない")
        criteria = fields.get("criteria")
        items = cast("list[object]", criteria) if isinstance(criteria, list) else []
        if not any(isinstance(c, str) and c.startswith("[critical]") for c in items):
            problems.append(f"{label} に [critical] の合否基準がない")
    return problems


def check_instructions() -> list[str]:
    problems: list[str] = []
    if not AGENTS_MD.is_file():
        return ["AGENTS.md がない"]
    lines = len(AGENTS_MD.read_text(encoding="utf-8").splitlines())
    if lines > AGENTS_MD_MAX_LINES:
        problems.append(
            f"AGENTS.md が {lines} 行（上限 {AGENTS_MD_MAX_LINES}）。詳細は docs/ かスキルへ移す"
        )
    if not CLAUDE_MD.is_file() or "@AGENTS.md" not in CLAUDE_MD.read_text(encoding="utf-8"):
        problems.append("CLAUDE.md が @AGENTS.md を import していない")
    return problems


def sync() -> int:
    want = skill_files(SOURCE)
    if TARGET.exists():
        shutil.rmtree(TARGET)
    for rel, content in want.items():
        dest = TARGET / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
    print(
        f"agents:sync: {len({r.split('/')[0] for r in want})} 個のスキルを .claude/skills/ へ複製しました"
    )
    agent_policy.write()
    print(
        "agents:sync: .agents/policy.toml を .claude/settings.json と .codex/rules/ へ書き出しました"
    )
    return 0


def check() -> int:
    problems = check_instructions() + agent_policy.problems()
    for skill_dir in sorted(p for p in SOURCE.iterdir() if p.is_dir()) if SOURCE.is_dir() else []:
        problems += check_skill(skill_dir)

    want, have = skill_files(SOURCE), skill_files(TARGET)
    stale = sorted(r for r in want.keys() | have.keys() if want.get(r) != have.get(r))
    if stale:
        problems.append(
            ".claude/skills/ が .agents/skills/ と違う: "
            + ", ".join(stale[:10])
            + (f" ほか {len(stale) - 10} 件" if len(stale) > 10 else "")
            + "。`mise run agents:sync` を実行する（.claude/skills/ は直接編集しない）"
        )
    for p in problems:
        print(f"- {p}")
    if problems:
        print(f"agents: {len(problems)} 件の問題があります")
        return 1
    print("agents: OK")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="スキルの同期と検査")
    parser.add_argument("--check", action="store_true", help="同期せずに検査だけする")
    opts = parser.parse_args(argv)
    return check() if opts.check else sync()


if __name__ == "__main__":
    sys.exit(main())
