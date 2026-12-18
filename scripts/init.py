"""テンプレートから作ったリポジトリを、自分のプロジェクト用にする。`mise run init` から呼ぶ（Issue #14）。

    python scripts/init.py                                   # 対話で 2 つ聞く（プロジェクト名、外すスタック）
    python scripts/init.py --name sales-etl --remove databricks --yes   # 聞かずに実行する

すること:
1. プロジェクト名を `pyproject.toml` / `package.json` / README の見出しに入れる
2. Python のパッケージ名（名前のハイフンを `_` に）に合わせて、パッケージのフォルダと import を変える。
   uv_build はフォルダを `pyproject.toml` の name から探すため、名前だけ変えるとビルドが失敗する
3. 外すスタックの「印」の間の行を消す。印は外せる設定の前後に付けたコメントで、
   開始は `>>> stack:` に、終了は `<<< stack:` にスタック名を続ける。コメント記号は問わない
4. `uv lock` と `agents_sync.py` で lockfile とエージェントの設定を作り直す

印はすべて先に検査し、壊れていれば何も書かずに失敗する。git 管理下のファイルだけを触るので、
結果が気に入らなければ `git checkout .` と `git clean -fd` で戻せる。標準ライブラリだけで書く。
"""

from __future__ import annotations

import argparse
import io
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

START = ">>> stack:"
END = "<<< stack:"
MARKER = re.compile(r"(>>>|<<<) stack:([a-z0-9][a-z0-9-]*)")

# テンプレートの今の名前。init はこれを新しい名前に置き換える
OLD_PACKAGE = "app"
OLD_NPM_NAME = "devenv-template"
OLD_TITLE = "DevelopEnvironmentTemplate"

PROJECT_NAME = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")

# 判断の経緯の記録。名前を書き換えない（古い名前のまま読めるほうが正しい）
HISTORY = ("docs/adr/", "docs/specs/")
# 生成物。init のあとに作り直すので、ここでは触らない
GENERATED = ("uv.lock", "pnpm-lock.yaml")
# Python のコードとして import を置き換える場所
PYTHON_DIRS = ("src/", "tests/")

# スタックを外したあと、その名前が残っていてはいけないファイル（テストで確かめる）
GONE_AFTER: dict[str, tuple[str, ...]] = {
    "databricks": (
        "mise.toml",
        "mise.local.toml.example",
        ".gitignore",
        ".claude/settings.json",
        ".codex/rules/default.rules",
    ),
}


class InitError(Exception):
    """人に見せる失敗。メッセージに直し方まで書く。"""


# ---- 印 ----


def blocks_in(text: str, where: str) -> list[tuple[str, int, int]]:
    """印の組（スタック名, 開始行, 終了行。0 始まり）を返す。壊れていれば InitError。"""
    found: list[tuple[str, int, int]] = []
    open_name: str | None = None
    open_line = 0
    for i, line in enumerate(text.splitlines()):
        m = MARKER.search(line)
        if not m:
            continue
        kind, name = m.groups()
        if kind == ">>>":
            if open_name is not None:
                raise InitError(
                    f"{where}:{i + 1}: `{open_name}` の印（{open_line + 1} 行目）が閉じる前に"
                    f" `{name}` の印が始まっている。印は入れ子にできない"
                )
            open_name, open_line = name, i
        else:
            if open_name is None:
                raise InitError(f"{where}:{i + 1}: `{name}` の終了の印に対応する開始の印がない")
            if name != open_name:
                raise InitError(
                    f"{where}:{i + 1}: 終了の印の名前 `{name}` が、開始の印"
                    f"（{open_line + 1} 行目）の `{open_name}` と違う"
                )
            found.append((name, open_line, i))
            open_name = None
    if open_name is not None:
        raise InitError(f"{where}:{open_line + 1}: `{open_name}` の印が閉じていない")
    return found


def strip_stacks(text: str, stacks: set[str], where: str) -> str:
    """指定したスタックの印の間（印の行を含む）を消す。"""
    drop: set[int] = set()
    for name, start, end in blocks_in(text, where):
        if name in stacks:
            drop.update(range(start, end + 1))
    if not drop:
        return text
    lines = text.splitlines(keepends=True)
    return "".join(line for i, line in enumerate(lines) if i not in drop)


# ---- 名前 ----


def package_name(project: str) -> str:
    if not PROJECT_NAME.match(project):
        raise InitError(
            f"プロジェクト名 `{project}` は使えない。英小文字で始め、英小文字・数字・ハイフンだけにする"
            "（例: sales-etl）"
        )
    return project.replace("-", "_")


def rename_text(rel: str, text: str, project: str) -> str:
    """1 ファイル分の名前の置き換え。rel は `/` 区切りのリポジトリ内のパス。"""
    if rel.startswith(HISTORY) or rel in GENERATED:
        return text
    pkg = package_name(project)
    text = text.replace(f"src/{OLD_PACKAGE}/", f"src/{pkg}/")
    if rel == "pyproject.toml":
        text = re.sub(
            rf'^name = "{OLD_PACKAGE}"$', f'name = "{project}"', text, count=1, flags=re.M
        )
    elif rel == "package.json":
        text = text.replace(f'"name": "{OLD_NPM_NAME}"', f'"name": "{project}"', 1)
    elif rel == "README.md":
        text = re.sub(rf"^# {OLD_TITLE}$", f"# {project}", text, count=1, flags=re.M)
    elif rel.endswith(".py") and rel.startswith(PYTHON_DIRS):
        text = re.sub(rf"\b(import|from) {OLD_PACKAGE}\b", rf"\1 {pkg}", text)
        text = re.sub(rf"(?<![\w.]){OLD_PACKAGE}\.(?=\w)", f"{pkg}.", text)
    return text


# ---- リポジトリ ----


def git(root: Path, *args: str) -> str:
    try:
        proc = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", check=True
        )
    except (OSError, subprocess.CalledProcessError) as e:
        raise InitError(f"git {' '.join(args)} が失敗した: {e}") from e
    return proc.stdout


def tracked_texts(root: Path) -> dict[str, str]:
    """git 管理下の文字列ファイル（パス → 内容）。読めないもの（画像など）は飛ばす。

    判断の経緯の記録（HISTORY）は印の説明を文字どおりに含むことがあるので、対象にしない。
    """
    texts: dict[str, str] = {}
    for rel in filter(None, git(root, "ls-files", "-z").split("\0")):
        path = root / rel
        if rel.startswith(HISTORY) or not path.is_file():
            continue
        try:
            texts[rel] = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
    return texts


def find_stacks(root: Path) -> set[str]:
    """リポジトリにある印のスタック名。印が壊れていれば InitError。"""
    return {
        name for rel, text in tracked_texts(root).items() for name, _, _ in blocks_in(text, rel)
    }


def run(
    root: Path, project: str, remove: set[str], *, lock: bool = True, sync: bool = True
) -> list[str]:
    """init の本体。変えたファイルの一覧を返す。"""
    pkg = package_name(project)
    if git(root, "status", "--porcelain").strip():
        raise InitError(
            "未コミットの変更がある。init は git で戻せる状態から始めるので、先にコミットする"
        )

    texts = tracked_texts(root)
    known = {name for rel, text in texts.items() for name, _, _ in blocks_in(text, rel)}
    unknown = remove - known
    if unknown:
        raise InitError(
            f"知らないスタック: {', '.join(sorted(unknown))}。"
            f"外せるのは {', '.join(sorted(known)) or '（なし）'}"
        )

    # すべて計算してから書く（途中で失敗して半端に書き換わらないように）
    changed: dict[str, str] = {}
    for rel, text in texts.items():
        new = rename_text(rel, strip_stacks(text, remove, rel), project)
        if new != text:
            changed[rel] = new

    for rel, text in changed.items():
        with (root / rel).open("w", encoding="utf-8", newline="") as f:
            f.write(text)
    moved: list[str] = []
    old_dir, new_dir = root / "src" / OLD_PACKAGE, root / "src" / pkg
    if pkg != OLD_PACKAGE and old_dir.is_dir():
        if new_dir.exists():
            raise InitError(f"src/{pkg}/ がすでにある。消すか別の名前にする")
        shutil.move(str(old_dir), str(new_dir))
        moved.append(f"src/{OLD_PACKAGE}/ → src/{pkg}/")

    if lock:
        step(root, ["uv", "lock"], "uv.lock を作り直す")
    if sync:
        step(
            root,
            [sys.executable, str(root / "scripts" / "agents_sync.py")],
            "エージェントの設定を作り直す",
        )
    # lockfile と生成物も含めて、git から見た変更を返す
    status = git(root, "status", "--porcelain", "--untracked-files=all")
    return [line[3:] for line in status.splitlines() if line.strip()] or sorted(changed) + moved


def step(root: Path, command: list[str], what: str) -> None:
    proc = subprocess.run(command, cwd=root, capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        raise InitError(f"{what}のに失敗した（{' '.join(command)}）:\n{proc.stdout}{proc.stderr}")


# ---- 入口 ----


def ask(prompt: str, default: str, read: Callable[[str], str]) -> str:
    answer = read(f"{prompt} [{default}]: " if default else f"{prompt}: ").strip()
    return answer or default


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="テンプレートを自分のプロジェクト用にする")
    parser.add_argument("--name", help="プロジェクト名（英小文字とハイフン。例: sales-etl）")
    parser.add_argument("--remove", help="外すスタック（カンマ区切り）。空なら何も外さない")
    parser.add_argument("--yes", action="store_true", help="確認せずに実行する")
    parser.add_argument("--root", type=Path, default=ROOT, help=argparse.SUPPRESS)
    parser.add_argument("--no-lock", action="store_true", help="uv lock を回さない")
    parser.add_argument("--no-sync", action="store_true", help="agents:sync を回さない")
    args = parser.parse_args(argv)
    root: Path = args.root

    try:
        known = find_stacks(root)
        project: str = args.name or ask("プロジェクト名（例: sales-etl）", root.name.lower(), input)
        package_name(project)
        raw: str = (
            args.remove
            if args.remove is not None
            else ask(
                f"外すスタック（{', '.join(sorted(known))}。カンマ区切り、なければ Enter）",
                "",
                input,
            )
        )
        remove = {s.strip() for s in raw.split(",") if s.strip()}
        print(f"プロジェクト名: {project}（Python パッケージ: {package_name(project)}）")
        print(f"外すスタック: {', '.join(sorted(remove)) or 'なし'}")
        if not args.yes and ask("実行しますか (y/N)", "", input).lower() not in ("y", "yes"):
            print("やめました")
            return 1
        changed = run(root, project, remove, lock=not args.no_lock, sync=not args.no_sync)
    except InitError as e:
        print(f"init: {e}", file=sys.stderr)
        return 1

    print(f"init: {len(changed)} 件を変えました")
    for item in changed:
        print(f"  {item}")
    print(
        "次に `mise install` → `mise run setup` → `mise run check` を実行し、結果をコミットしてください"
    )
    print("やり直すときは `git checkout .` と `git clean -fd` で元に戻せます")
    return 0


if __name__ == "__main__":
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
