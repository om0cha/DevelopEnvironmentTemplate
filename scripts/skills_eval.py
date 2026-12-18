"""スキルの定量評価。`mise run skills:eval [-- <スキル名>...]` から呼ぶ（ADR-0012）。

各スキルの evals/evals.json のケースを、Claude Code と Codex のヘッドレス実行で解かせ、
別の実行（judge）に合否基準ごとの判定をさせて、合格率・トークン・所要時間を記録する。

- 実行は一時的な git worktree の中で行い、作業ツリーを汚さない（未コミットのスキルの変更は複製して評価する）
- 結果は .logs/skills-eval/<日時>.jsonl に 1 行 1 ケースで残し、画面には集計表だけを出す
- ケースの合格 = [critical] の基準がすべて合格。スコア = 合格した基準の割合
- ハーネスの CLI の出力形式は 2026-12 時点のもの。変わったら parse_* を直す

使い方:
    python scripts/skills_eval.py                    # すべてのスキル、入っているハーネスすべて
    python scripts/skills_eval.py spec tdd --harness claude --repeat 3
    python scripts/skills_eval.py --dry-run          # 実行せず、ケースの一覧だけ出す
"""

from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / ".agents" / "skills"
LOG_DIR = ROOT / ".logs" / "skills-eval"
HARNESSES = ("claude", "codex")
CRITICAL = "[critical]"
MAX_CHANGES_CHARS = 20_000
TIMEOUT_SECONDS = 900


@dataclass
class Case:
    skill: str
    id: str
    prompt: str
    criteria: list[str]


@dataclass
class RunOutput:
    """1 回のハーネス実行の結果。トークン数が取れないハーネスでは 0。

    text は最後の発言（judge の JSON を読むのに使う）。transcript はセッション中の発言すべてで、
    対話で人が目にするものと同じ。最後のターンがツール呼び出しやフックの後始末で空になっても、
    途中で人に伝えた内容を採点できるように、作業結果の採点には transcript を渡す。
    """

    text: str
    transcript: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    ok: bool = True


@dataclass
class CaseResult:
    skill: str
    case: str
    harness: str
    passed: bool
    score: float
    seconds: float
    input_tokens: int
    output_tokens: int
    judgements: list[dict[str, Any]] = field(default_factory=lambda: [])
    error: str = ""


# ---- ケースの読み込み ----


def load_cases(names: Sequence[str]) -> list[Case]:
    cases: list[Case] = []
    for evals in sorted(SKILLS_DIR.glob("*/evals/evals.json")):
        skill = evals.parent.parent.name
        if names and skill not in names:
            continue
        data = json.loads(evals.read_text(encoding="utf-8"))
        for c in data["cases"]:
            cases.append(
                Case(skill, str(c["id"]), str(c["prompt"]), [str(x) for x in c["criteria"]])
            )
    return cases


# ---- ハーネスの出力の解釈 ----


def as_dict(value: object) -> dict[str, Any]:
    if isinstance(value, dict):
        return {str(k): v for k, v in cast("dict[object, Any]", value).items()}
    return {}


def as_int(value: object) -> int:
    return value if isinstance(value, int) else 0


def parse_claude_output(stdout: str) -> RunOutput:
    """`claude -p --output-format stream-json --verbose` の出力（1 行 1 イベントの JSONL）。

    assistant イベントの text ブロックを順に集め、最後の result イベントから最後の発言とトークンを取る。
    """
    texts: list[str] = []
    data: dict[str, Any] = {}
    for line in stdout.splitlines():
        try:
            event = as_dict(json.loads(line))
        except json.JSONDecodeError:
            continue
        if event.get("type") == "assistant":
            content: object = as_dict(event.get("message")).get("content")
            for block in cast("list[object]", content) if isinstance(content, list) else []:
                b = as_dict(block)
                if b.get("type") == "text" and isinstance(b.get("text"), str) and b["text"].strip():
                    texts.append(str(b["text"]))
        elif event.get("type") == "result":
            data = event
    if not data:
        return RunOutput(text=stdout, transcript=stdout, ok=False)
    usage = as_dict(data.get("usage"))
    tokens_in = sum(
        as_int(usage.get(k))
        for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    )
    return RunOutput(
        text=str(data.get("result", "")),
        transcript="\n\n".join(texts),
        input_tokens=tokens_in,
        output_tokens=as_int(usage.get("output_tokens")),
        ok=not data.get("is_error", False),
    )


def parse_codex_output(stdout: str) -> RunOutput:
    """`codex exec --json` の出力（1 行 1 イベントの JSONL）。エージェントの発言とトークンを拾う。"""
    texts: list[str] = []
    out = RunOutput(text="")
    for line in stdout.splitlines():
        try:
            event = as_dict(json.loads(line))
        except json.JSONDecodeError:
            continue
        item = as_dict(event.get("item"))
        if item.get("type") == "agent_message" and isinstance(item.get("text"), str):
            out.text = str(item["text"])
            texts.append(out.text)
        usage = as_dict(event.get("usage"))
        if usage:
            out.input_tokens += as_int(usage.get("input_tokens"))
            out.output_tokens += as_int(usage.get("output_tokens"))
        if event.get("type") in ("error", "turn.failed"):
            out.ok = False
    out.transcript = "\n\n".join(texts)
    return out


def harness_command(harness: str, prompt: str) -> list[str]:
    if harness == "claude":
        return [
            "claude",
            "-p",
            prompt,
            "--output-format",
            "stream-json",
            "--verbose",
            "--permission-mode",
            "acceptEdits",
        ]
    return ["codex", "exec", "--json", "--sandbox", "workspace-write", prompt]


def parse_output(harness: str, stdout: str) -> RunOutput:
    return parse_claude_output(stdout) if harness == "claude" else parse_codex_output(stdout)


# ---- 判定 ----


def judge_prompt(case: Case, answer: str, changes: str) -> str:
    numbered = "\n".join(f"{i}. {c}" for i, c in enumerate(case.criteria))
    return (
        "あなたは採点者です。エージェントの作業結果が各基準を満たすかを判定してください。\n"
        "推測で合格にせず、根拠が結果の中にない基準は不合格にしてください。\n"
        'JSON だけを返してください: {"results": [{"index": 0, "pass": true, "reason": "..."}]}\n\n'
        f"## 依頼\n{case.prompt}\n\n## 基準\n{numbered}\n\n"
        f"## エージェントの発言（セッション中のすべて。人はこれを読む）\n{answer or '(発言なし)'}\n\n## ファイルの変更\n{changes or '(変更なし)'}\n"
    )


def parse_judgement(text: str, criteria: Sequence[str]) -> list[dict[str, Any]]:
    """judge の返答から基準ごとの合否を取り出す。読めない基準は不合格にする。"""
    start, end = text.find("{"), text.rfind("}")
    results: dict[int, dict[str, Any]] = {}
    if 0 <= start < end:
        try:
            data = as_dict(json.loads(text[start : end + 1]))
        except json.JSONDecodeError:
            data = {}
        raw: object = data.get("results")
        for r in cast("list[object]", raw) if isinstance(raw, list) else []:
            d = as_dict(r)
            index = d.get("index")
            if isinstance(index, int) and 0 <= index < len(criteria):
                results[index] = {"pass": d.get("pass") is True, "reason": str(d.get("reason", ""))}
    return [
        {
            "criterion": c,
            **results.get(i, {"pass": False, "reason": "judge の返答から読めなかった"}),
        }
        for i, c in enumerate(criteria)
    ]


def score(judgements: Sequence[dict[str, Any]]) -> tuple[bool, float]:
    if not judgements:
        return False, 0.0
    critical_ok = all(j["pass"] for j in judgements if str(j["criterion"]).startswith(CRITICAL))
    return critical_ok, sum(1 for j in judgements if j["pass"]) / len(judgements)


# ---- 実行 ----


def run(cmd: list[str], cwd: Path) -> tuple[int, str]:
    exe = shutil.which(cmd[0])
    if exe is None:
        return 127, f"{cmd[0]} が見つからない"
    try:
        proc = subprocess.run(
            [exe, *cmd[1:]],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return 124, f"{TIMEOUT_SECONDS} 秒で打ち切った"
    return proc.returncode, proc.stdout if proc.returncode == 0 else proc.stdout + proc.stderr


def prepare_worktree(dest: Path) -> None:
    subprocess.run(
        ["git", "worktree", "add", "--detach", "--quiet", str(dest), "HEAD"], cwd=ROOT, check=True
    )
    # 未コミットのスキルの変更も評価できるよう、現在のスキルを複製する
    for rel in (Path(".agents/skills"), Path(".claude/skills")):
        src = ROOT / rel
        if src.is_dir():
            shutil.rmtree(dest / rel, ignore_errors=True)
            shutil.copytree(src, dest / rel)
    subprocess.run(["git", "add", "-A"], cwd=dest, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=eval",
            "-c",
            "user.email=eval@localhost",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "eval base",
        ],
        cwd=dest,
        check=True,
    )


def collect_changes(worktree: Path) -> str:
    subprocess.run(["git", "add", "-A"], cwd=worktree, check=False)
    diff = subprocess.run(
        ["git", "diff", "--cached", "--stat", "--patch"],
        cwd=worktree,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    ).stdout
    return diff[:MAX_CHANGES_CHARS]


def eval_case(case: Case, harness: str, judge: str) -> CaseResult:
    base = Path(tempfile.mkdtemp(prefix="skills-eval-"))
    worktree = base / "repo"
    start = time.monotonic()
    try:
        prepare_worktree(worktree)
        code, stdout = run(harness_command(harness, case.prompt), worktree)
        seconds = time.monotonic() - start
        out = parse_output(harness, stdout)
        if code != 0 or not out.ok:
            return CaseResult(
                case.skill,
                case.id,
                harness,
                False,
                0.0,
                seconds,
                out.input_tokens,
                out.output_tokens,
                error=stdout[-2000:],
            )
        changes = collect_changes(worktree)
        jcode, jout = run(harness_command(judge, judge_prompt(case, out.transcript, changes)), base)
        judgements = parse_judgement(
            parse_output(judge, jout).text if jcode == 0 else "", case.criteria
        )
        passed, ratio = score(judgements)
        return CaseResult(
            case.skill,
            case.id,
            harness,
            passed,
            ratio,
            seconds,
            out.input_tokens,
            out.output_tokens,
            judgements,
        )
    finally:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(worktree)],
            cwd=ROOT,
            check=False,
            capture_output=True,
        )
        shutil.rmtree(base, ignore_errors=True)


def summarize(results: Sequence[CaseResult]) -> list[str]:
    lines = [
        f"{'skill':<12} {'harness':<8} {'合格':>7} {'スコア':>6} {'in tok':>9} {'out tok':>8} {'秒':>6}"
    ]
    keys = sorted({(r.skill, r.harness) for r in results})
    for skill, harness in keys:
        rs = [r for r in results if r.skill == skill and r.harness == harness]
        n = len(rs)
        passed = sum(1 for r in rs if r.passed)
        lines.append(
            f"{skill:<12} {harness:<8} {passed:>3}/{n:<3} {sum(r.score for r in rs) / n:>6.0%} "
            f"{sum(r.input_tokens for r in rs) // n:>9} {sum(r.output_tokens for r in rs) // n:>8} "
            f"{sum(r.seconds for r in rs) / n:>6.0f}"
        )
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="スキルの定量評価")
    parser.add_argument("skills", nargs="*", help="評価するスキル名（省略するとすべて）")
    parser.add_argument("--harness", choices=[*HARNESSES, "all"], default="all")
    parser.add_argument("--judge", choices=HARNESSES, default="claude", help="判定に使うハーネス")
    parser.add_argument(
        "--repeat", type=int, default=1, help="ケースごとの試行回数（ばらつきを見る）"
    )
    parser.add_argument("--dry-run", action="store_true", help="実行せず、ケースの一覧だけ出す")
    opts = parser.parse_args(argv)

    cases = load_cases(opts.skills)
    if not cases:
        print("skills:eval: 対象のケースがありません")
        return 2
    wanted = HARNESSES if opts.harness == "all" else (opts.harness,)
    harnesses = [h for h in wanted if shutil.which(h)]
    if opts.dry_run:
        for c in cases:
            print(
                f"{c.skill}/{c.id}: 基準 {len(c.criteria)} 件（critical {sum(x.startswith(CRITICAL) for x in c.criteria)}）"
            )
        print(f"使えるハーネス: {', '.join(harnesses) or 'なし'}")
        return 0
    if not harnesses or shutil.which(opts.judge) is None:
        print(
            f"skills:eval: ハーネス（{', '.join(wanted)}）か judge（{opts.judge}）が PATH にありません"
        )
        return 2

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = LOG_DIR / f"{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}.jsonl"
    results: list[CaseResult] = []
    for case in cases:
        for harness in harnesses:
            for _ in range(opts.repeat):
                r = eval_case(case, harness, opts.judge)
                results.append(r)
                with log.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(asdict(r), ensure_ascii=False) + "\n")
                mark = "✓" if r.passed else "✗"
                print(
                    f"{mark} {r.skill}/{r.case} [{harness}] {r.score:.0%} {r.seconds:.0f}s",
                    flush=True,
                )

    print("\n".join(summarize(results)))
    print(f"詳細: {log.relative_to(ROOT).as_posix()}")
    return 0 if all(r.passed for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
