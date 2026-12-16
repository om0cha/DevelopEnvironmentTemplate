"""開発環境の診断。`mise run doctor` から呼ぶ。

標準ライブラリだけで書く（setup 前でも、Mac / Windows のどちらでも動かすため）。
出力は「問題の箇所と直し方」だけに絞り、エージェントが読んで自己修正できるようにする。
終了コード: 0 = 問題なし, 1 = 必須項目に問題あり。
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IS_WINDOWS = platform.system() == "Windows"


@dataclass(frozen=True)
class Tool:
    """mise.toml の [tools] のキーと、実行ファイル名・版の取り方の対応。"""

    key: str
    command: str
    version_args: tuple[str, ...]


TOOLS = (
    Tool("python", "python", ("--version",)),
    Tool("node", "node", ("--version",)),
    Tool("uv", "uv", ("--version",)),
    Tool("npm:pnpm", "pnpm", ("--version",)),
    Tool("aws-cli", "aws", ("--version",)),
    Tool("databricks-cli", "databricks", ("--version",)),
    Tool("gh", "gh", ("--version",)),
)


@dataclass
class Report:
    errors: list[str]
    warnings: list[str]

    def error(self, what: str, fix: str) -> None:
        self.errors.append(f"{what}\n    直し方: {fix}")

    def warn(self, what: str, fix: str) -> None:
        self.warnings.append(f"{what}\n    直し方: {fix}")


def run(*args: str) -> str | None:
    """コマンドを実行して標準出力を返す。失敗したら None。"""
    exe = shutil.which(args[0])
    if exe is None:
        return None
    try:
        result = subprocess.run(
            [exe, *args[1:]], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return (result.stdout or result.stderr).strip()


def expected_versions() -> dict[str, str]:
    with (ROOT / "mise.toml").open("rb") as f:
        return {k: str(v) for k, v in tomllib.load(f).get("tools", {}).items()}


def first_version(text: str) -> str | None:
    match = re.search(r"\d+\.\d+(?:\.\d+)?", text)
    return match.group(0) if match else None


def version_matches(actual: str, expected: str) -> bool:
    """mise の版指定（"3.12" のような前方一致を含む）に合っているか。"""
    if expected == "latest":
        return True
    return actual == expected or actual.startswith(expected + ".")


def check_mise(report: Report) -> None:
    if shutil.which("mise") is None:
        report.error(
            "mise が見つからない",
            "Mac: `brew install mise` / Windows: `winget install jdx.mise` の後、シェルで `mise activate` を有効にする",
        )


def check_tools(report: Report) -> None:
    expected = expected_versions()
    for tool in TOOLS:
        want = expected.get(tool.key)
        if want is None:
            continue
        out = run(tool.command, *tool.version_args)
        if out is None:
            report.error(f"{tool.command} が見つからない（mise.toml: {tool.key} = {want}）", "`mise install`")
            continue
        have = first_version(out)
        if have is None or not version_matches(have, want):
            report.error(
                f"{tool.command} の版が違う（期待 {want}, 実際 {have}）",
                "`mise install` の後、mise が有効なシェルで実行しているか確認する（`mise doctor`）",
            )


def check_setup(report: Report) -> None:
    if not (ROOT / ".venv").is_dir():
        report.error("Python の仮想環境（.venv）がない", "`mise run setup`")
    if not (ROOT / "node_modules").is_dir():
        report.error("Node の依存（node_modules）がない", "`mise run setup`")


def check_git(report: Report) -> None:
    autocrlf = run("git", "config", "--get", "core.autocrlf")
    if autocrlf == "true":
        report.warn(
            "git の core.autocrlf が true（改行は .gitattributes で LF に固定している）",
            "`git config core.autocrlf false`",
        )
    if IS_WINDOWS and run("git", "config", "--get", "core.longpaths") != "true":
        report.warn(
            "Windows で長いパスが扱えない設定（node_modules で失敗しやすい）",
            "`git config --global core.longpaths true`",
        )


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    report = Report(errors=[], warnings=[])
    check_mise(report)
    check_tools(report)
    check_setup(report)
    check_git(report)

    for item in report.warnings:
        print(f"[warn]  {item}")
    for item in report.errors:
        print(f"[error] {item}")

    if report.errors:
        print(f"doctor: {len(report.errors)} 件の問題があります")
        return 1
    print(f"doctor: OK（警告 {len(report.warnings)} 件, {platform.system()} {os.name}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
