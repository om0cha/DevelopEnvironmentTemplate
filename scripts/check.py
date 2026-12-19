"""品質ゲートの実行。`mise run check`（全体）と `mise run check:fast`（変更ファイルのみ）から呼ぶ。

人とエージェントが同じ入口で同じ結果を得るためのランナー（ADR-0011）。
- 画面には「失敗した検査・失敗箇所の抜粋・直し方」だけを出す（エージェントの文脈を汚さない）
- 各検査の全出力は .logs/check/<検査名>.log、結果の一覧は .logs/check/summary.json に残す
- 標準ライブラリだけで書き、Mac / Windows / Linux で同じように動かす

終了コード: 0 = すべて成功, 1 = 失敗あり, 2 = 使い方の誤り。
"""

from __future__ import annotations

import argparse
import fnmatch
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CDK_DIR = ROOT / "infra" / "cdk"
LOG_DIR = ROOT / ".logs" / "check"
IS_WINDOWS = os.name == "nt"
EXCERPT_LINES = 20
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def tool_dirs() -> list[Path]:
    """検査ツールを探す場所。プロジェクトの .venv と node_modules を PATH より優先する。"""
    venv_bin = ROOT / ".venv" / ("Scripts" if IS_WINDOWS else "bin")
    return [venv_bin, ROOT / "node_modules" / ".bin", CDK_DIR / "node_modules" / ".bin"]


def find_tool(name: str) -> str | None:
    search = os.pathsep.join([*map(str, tool_dirs()), os.environ.get("PATH", "")])
    return shutil.which(name, path=search)


@dataclass
class Step:
    """1 つの検査。

    patterns: check:fast で、変更ファイルがこのどれかに合うときだけ実行する（ROOT からの相対パス）
    pass_files: check:fast で、合ったファイルだけを引数に渡す（False なら全体を検査する）
    file_patterns: pass_files のとき引数に渡すファイル（既定は patterns と同じ）。
        設定ファイルの変更で検査を走らせつつ、設定ファイル自体は渡さないときに使う
    fast: check:fast でも実行するか（重い検査は check だけで実行する）
    """

    name: str
    tool: str
    args: list[str]
    hint: str
    patterns: tuple[str, ...]
    cwd: Path = ROOT
    pass_files: bool = False
    file_patterns: tuple[str, ...] | None = None
    fast: bool = True
    fast_args: list[str] | None = None


def steps() -> list[Step]:
    py = ("*.py", "pyproject.toml")
    # >>> stack:cdk
    cdk = ("infra/cdk/*",)
    # <<< stack:cdk
    return [
        Step(
            name="ruff-lint",
            tool="ruff",
            args=["check", "--output-format", "concise", "--no-cache"],
            hint="`mise run fmt` で自動修正できるものは直る。残りは表示された規則を見て手で直す",
            patterns=py,
            pass_files=True,
            file_patterns=("*.py",),
        ),
        Step(
            name="ruff-format",
            tool="ruff",
            args=["format", "--check", "--no-cache"],
            hint="`mise run fmt`",
            patterns=py,
            pass_files=True,
            file_patterns=("*.py",),
        ),
        Step(
            name="pyright",
            tool="pyright",
            args=[],
            hint="型の誤りを直す。外部ライブラリの型がないときは stub を入れる",
            patterns=py,
        ),
        Step(
            name="pytest",
            tool="pytest",
            args=[],
            hint="失敗したテストを直す。カバレッジ不足なら tests/ にテストを足す",
            patterns=(*py, "tests/*"),
        ),
        Step(
            name="biome",
            tool="biome",
            args=["check", "--colors=off"],
            fast_args=[
                "check",
                "--colors=off",
                "--no-errors-on-unmatched",
                "--files-ignore-unknown=true",
            ],
            hint="`mise run fmt` で整形と import 順は直る。lint の指摘は手で直す",
            patterns=("*.ts", "*.js", "*.mjs", "*.cjs", "*.json", "*.jsonc"),
            pass_files=True,
        ),
        # >>> stack:cdk
        Step(
            name="tsc",
            tool="tsc",
            args=["--noEmit", "--pretty", "false"],
            hint="型の誤りを直す（infra/cdk/tsconfig.json は strict）",
            patterns=cdk,
            cwd=CDK_DIR,
        ),
        Step(
            name="vitest",
            tool="vitest",
            args=["run", "--reporter=dot"],
            hint="テストを直す。テンプレートを意図して変えたなら `cd infra/cdk && pnpm run test -u` でスナップショットを更新",
            patterns=cdk,
            cwd=CDK_DIR,
        ),
        Step(
            name="cdk-synth",
            tool="cdk",
            args=["synth", "--quiet", "--no-notices"],
            hint="synth のエラーを直す。cdk-nag の指摘は直すか、理由を書いて Validations.of(x).acknowledge() する",
            patterns=cdk,
            cwd=CDK_DIR,
            fast=False,
        ),
        # <<< stack:cdk
        # >>> stack:cdk,cfn
        Step(
            name="cfn-lint",
            tool="cfn-lint",
            args=["--format", "parseable"],
            hint="CloudFormation テンプレートの指摘を直す（CDK の出力なら元の CDK コードで）",
            patterns=("infra/cdk/*", "infra/cfn/*", ".cfnlintrc.yaml"),
            fast=False,
        ),
        # <<< stack:cdk,cfn
        Step(
            name="markdownlint",
            tool="markdownlint-cli2",
            args=[],
            hint="`mise run fmt` で直るものが多い。規則は .markdownlint-cli2.jsonc",
            patterns=("*.md", ".markdownlint-cli2.jsonc"),
            pass_files=True,
            file_patterns=("*.md",),
        ),
        Step(
            name="yamllint",
            tool="yamllint",
            args=["-f", "parsable", "--strict", "."],
            fast_args=["-f", "parsable", "--strict"],
            hint="表示された行を直す。規則は .yamllint.yaml",
            patterns=("*.yaml", "*.yml", ".yamllint.yaml"),
            pass_files=True,
        ),
        Step(
            name="taplo",
            tool="taplo",
            args=["fmt", "--check"],
            hint="`mise run fmt`",
            patterns=("*.toml",),
            pass_files=True,
        ),
        Step(
            name="zizmor",
            tool="zizmor",
            args=["--offline", "--no-progress", "--format", "plain", ".github"],
            hint="GitHub Actions の指摘を直す（SHA 固定、permissions の最小化、persist-credentials: false など）。ADR-0013",
            patterns=(".github/*",),
        ),
        Step(
            name="agents",
            tool="python",
            args=[str(ROOT / "scripts" / "agents_sync.py"), "--check"],
            hint="`mise run agents:sync` で .claude/skills/ を更新する。スキルの規約は ADR-0012",
            patterns=("AGENTS.md", "CLAUDE.md", ".agents/*", ".claude/*"),
        ),
        Step(
            name="gitleaks",
            tool="gitleaks",
            args=["git", "--redact", "--verbose", "--no-banner", "--log-level", "warn"],
            fast_args=[
                "git",
                "--pre-commit",
                "--staged",
                "--redact",
                "--verbose",
                "--no-banner",
                "--log-level",
                "warn",
            ],
            hint="秘密情報をファイルから消し、.env か SSO プロファイルに移す（ADR-0010）。誤検知なら .gitleaks.toml の allowlist に理由付きで足す",
            patterns=("*",),
        ),
    ]


def git_lines(*args: str) -> list[str]:
    try:
        out = subprocess.run(
            ["git", *args],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return []
    return [line for line in out.splitlines() if line]


def changed_files(staged_only: bool) -> list[str]:
    """check:fast の対象。staged_only なら git hook 用にステージ済みのものだけ。"""
    files = set(git_lines("diff", "--cached", "--name-only", "--diff-filter=ACMR"))
    if not staged_only:
        files |= set(git_lines("diff", "--name-only", "--diff-filter=ACMR"))
        files |= set(git_lines("ls-files", "--others", "--exclude-standard"))
    return sorted(f for f in files if (ROOT / f).is_file())


def matches(path: str, patterns: Sequence[str]) -> bool:
    name = path.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatch(path, p) or fnmatch.fnmatch(name, p) for p in patterns)


@dataclass
class Result:
    name: str
    status: str  # "ok" | "fail" | "skip"
    seconds: float
    excerpt: list[str]
    hint: str
    log: str


def excerpt_of(output: str) -> list[str]:
    """失敗の抜粋。空行と装飾を落とし、先頭から EXCERPT_LINES 行まで。"""
    lines = [ANSI.sub("", line).rstrip() for line in output.splitlines()]
    lines = [line for line in lines if line.strip() and not set(line.strip()) <= set("━─-=│ ")]
    if len(lines) > EXCERPT_LINES:
        rest = len(lines) - EXCERPT_LINES
        lines = [*lines[:EXCERPT_LINES], f"... ほか {rest} 行"]
    return lines


def run_step(step: Step, fast: bool, files: list[str]) -> Result:
    log_path = LOG_DIR / f"{step.name}.log"
    rel_log = log_path.relative_to(ROOT).as_posix()
    exe = find_tool(step.tool)
    if exe is None:
        hint = "`mise install` でツールを入れる" if step.tool == "gitleaks" else "`mise run setup`"
        return Result(step.name, "fail", 0.0, [f"{step.tool} が見つからない"], hint, rel_log)

    args = list(step.fast_args if fast and step.fast_args is not None else step.args)
    if fast and step.pass_files:
        cwd_prefix = step.cwd.relative_to(ROOT).as_posix()
        file_patterns = step.file_patterns or step.patterns
        selected = [f for f in files if matches(f, file_patterns)]
        if not selected:
            # 設定ファイルだけが変わったときは全体を検査する
            args = list(step.args)
        for f in selected:
            # cwd が ROOT 以外なら、そこからの相対パスにする
            rel = f.removeprefix(f"{cwd_prefix}/") if cwd_prefix != "." else f
            args.append(rel)

    # 検査ツールが呼ぶ子プロセス（cdk → tsx など）も同じツールを見つけられるようにする
    path = os.pathsep.join([*map(str, tool_dirs()), os.environ.get("PATH", "")])
    env = {**os.environ, "PATH": path, "NO_COLOR": "1", "FORCE_COLOR": "0"}
    start = time.monotonic()
    try:
        proc = subprocess.run(
            [exe, *args],
            cwd=step.cwd,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        code, output = proc.returncode, proc.stdout + proc.stderr
    except OSError as e:
        code, output = 127, str(e)
    seconds = time.monotonic() - start

    log_path.write_text(
        f"$ {step.tool} {' '.join(args)}\n(cwd: {step.cwd})\n\n{output}", encoding="utf-8"
    )
    if code == 0:
        return Result(step.name, "ok", seconds, [], step.hint, rel_log)
    return Result(step.name, "fail", seconds, excerpt_of(output), step.hint, rel_log)


def main(argv: Sequence[str] | None = None) -> int:
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument(
        "--fast", action="store_true", help="変更ファイルに関係する軽い検査だけ実行する"
    )
    parser.add_argument(
        "--staged",
        action="store_true",
        help="--fast の対象をステージ済みのファイルに限る（git hook 用）",
    )
    parser.add_argument(
        "--only",
        action="append",
        default=[],
        metavar="NAME",
        help="指定した検査だけ実行する（複数可）",
    )
    opts = parser.parse_args(argv)

    all_steps = steps()
    known = {s.name for s in all_steps}
    unknown = [n for n in opts.only if n not in known]
    if unknown:
        print(f"check: 知らない検査名 {unknown}。使えるのは {sorted(known)}")
        return 2

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    files = changed_files(opts.staged) if opts.fast else []
    results: list[Result] = []
    for step in all_steps:
        if opts.only and step.name not in opts.only:
            continue
        targets = [f for f in files if matches(f, step.patterns)]
        if opts.fast and (not step.fast or not targets):
            results.append(Result(step.name, "skip", 0.0, [], step.hint, ""))
            continue
        results.append(run_step(step, opts.fast, targets))

    ran = [r for r in results if r.status != "skip"]
    failed = [r for r in ran if r.status == "fail"]
    (LOG_DIR / "summary.json").write_text(
        json.dumps(
            {
                "mode": "fast" if opts.fast else "full",
                "files": files,
                "results": [
                    {
                        "name": r.name,
                        "status": r.status,
                        "seconds": round(r.seconds, 2),
                        "log": r.log,
                    }
                    for r in results
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
        errors="replace",
    )

    for r in ran:
        mark = "✓" if r.status == "ok" else "✗"
        print(f"{mark} {r.name} ({r.seconds:.1f}s)")
        if r.status == "fail":
            for line in r.excerpt:
                print(f"    {line}")
            print(f"    直し方: {r.hint}")
            print(f"    全出力: {r.log}")
    mode = "check:fast" if opts.fast else "check"
    if opts.fast and not ran:
        print(f"{mode}: 対象の変更がないため、検査をしませんでした")
        return 0
    print(
        f"{mode}: {len(ran)} 件中 {len(ran) - len(failed)} 件成功, {len(failed)} 件失敗（詳細: .logs/check/）"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
