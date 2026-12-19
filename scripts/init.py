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
import locale
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import cast

ROOT = Path(__file__).resolve().parent.parent

START = ">>> stack:"
END = "<<< stack:"
LINE = "stack-line:"
# スタック名はカンマで列べられる（列べたスタックをすべて外したときだけ消える）
_NAMES = r"[a-z0-9][a-z0-9-]*(?:,[a-z0-9][a-z0-9-]*)*"
MARKER = re.compile(rf"(>>>|<<<) stack:({_NAMES})")
LINE_MARKER = re.compile(rf"stack-line:({_NAMES})")
# init がいつも外すスタック。テンプレートだけに要るもの（Template repository の設定など）に付ける
TEMPLATE = "template"
# ファイルやディレクトリを丸ごと消すときの一覧（スタック名 → paths）
STACKS_FILE = "stacks.toml"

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
    """印の組（スタック名, 開始行, 終了行。0 始まり）を返す。壊れていれば InitError。

    スタック名はカンマ区切りのまま返す（`cdk,cfn`）。1 行の印は開始行と終了行が同じ組になる。
    """
    found: list[tuple[str, int, int]] = []
    open_name: str | None = None
    open_line = 0
    for i, line in enumerate(text.splitlines()):
        single = LINE_MARKER.search(line)
        if single:
            if open_name is not None:
                raise InitError(
                    f"{where}:{i + 1}: `{open_name}` の印（{open_line + 1} 行目）の中に 1 行の印がある"
                )
            found.append((single.group(1), i, i))
            continue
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
    """指定したスタックの印の間（印の行を含む）を消す。

    消した跡で空行が重ならないように、前後の空行の並びのうち短いほうの数だけ、後ろの空行を消す
    （ファイルの先頭なら後ろの空行を、末尾なら前の空行をすべて消す）。整形の検査を通すため。
    """
    lines = text.splitlines(keepends=True)
    drop: set[int] = set()

    def blank_run(indices: range) -> tuple[list[int], bool]:
        """indices の順に、消さない行のうち空行を集める。ファイルの端まで空行なら True も返す。"""
        run: list[int] = []
        for i in indices:
            if i in drop:
                continue
            if lines[i].strip():
                return run, False
            run.append(i)
        return run, True

    for name, start, end in blocks_in(text, where):
        if not removed(name, stacks):
            continue
        drop.update(range(start, end + 1))
        before, at_start = blank_run(range(start - 1, -1, -1))
        after, at_end = blank_run(range(end + 1, len(lines)))
        if at_end:
            drop.update(before + after)
        elif at_start:
            drop.update(after)
        else:
            drop.update(after[: min(len(before), len(after))])
    if not drop:
        return text
    return "".join(line for i, line in enumerate(lines) if i not in drop)


def names(name: str) -> set[str]:
    return set(name.split(","))


def removed(name: str, stacks: set[str]) -> bool:
    """`cdk,cfn` のような名前の印が、外すスタックの集まりで消えるか（template はいつも消える）。"""
    return names(name) <= stacks | {TEMPLATE}


def stack_paths(texts: dict[str, str]) -> dict[str, list[str]]:
    """stacks.toml の「スタック名 → 丸ごと消すパス」。形が違えば InitError。"""
    raw = texts.get(STACKS_FILE)
    if raw is None:
        return {}
    try:
        data = tomllib.loads(raw)
    except tomllib.TOMLDecodeError as e:
        raise InitError(f"{STACKS_FILE} を読めない: {e}") from e
    table: dict[str, list[str]] = {}
    for name, value in data.items():
        paths: object = (
            cast("dict[str, object]", value).get("paths") if isinstance(value, dict) else None
        )
        if not re.fullmatch(_NAMES, name) or not isinstance(paths, list):
            raise InitError(
                f"{STACKS_FILE} の `[{name}]` は `paths = [...]` を持つスタック名の表にする"
            )
        table[name] = [str(p) for p in cast("list[object]", paths)]
    return table


def checked_path(root: Path, rel: str) -> Path:
    """stacks.toml のパスを、リポジトリの中に実在するものに限る。"""
    path = (root / rel).resolve()
    if Path(rel).is_absolute() or not path.is_relative_to(root.resolve()) or not path.exists():
        raise InitError(
            f"{STACKS_FILE} のパス `{rel}` がない、またはリポジトリの外を指している。"
            "リポジトリ直下からの相対パスで、実在するものを書く"
        )
    return path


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
            ["git", *args],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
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
    return known_stacks(tracked_texts(root))


def known_stacks(texts: dict[str, str]) -> set[str]:
    """印と stacks.toml に出てくるスタック名（template を除く）。印が壊れていれば InitError。"""
    found = {
        n for rel, text in texts.items() for name, _, _ in blocks_in(text, rel) for n in names(name)
    }
    found |= {n for name in stack_paths(texts) for n in names(name)}
    return found - {TEMPLATE}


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
    known = known_stacks(texts)
    if TEMPLATE in remove:
        raise InitError(f"`{TEMPLATE}` は init がいつも外すので、選べない")
    unknown = remove - known
    if unknown:
        raise InitError(
            f"知らないスタック: {', '.join(sorted(unknown))}。"
            f"外せるのは {', '.join(sorted(known)) or '（なし）'}"
        )

    # すべて計算し、確かめてから書く（途中で失敗して半端に書き換わらないように）
    doomed = [
        checked_path(root, rel)
        for name, paths in stack_paths(texts).items()
        for rel in paths
        if removed(name, remove)
    ]

    def gone(rel: str) -> bool:
        path = (root / rel).resolve()
        return any(path == d or path.is_relative_to(d) for d in doomed)

    changed: dict[str, str] = {}
    for rel, text in texts.items():
        if gone(rel):
            continue
        new = rename_text(rel, strip_stacks(text, remove, rel), project)
        if new != text:
            changed[rel] = new

    for path in doomed:
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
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
        if (root / "pnpm-lock.yaml").exists():
            step(root, ["pnpm", "install", "--lockfile-only"], "pnpm-lock.yaml を作り直す")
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
    # Windows では pnpm などが pnpm.cmd / .ps1 の形で入る。CreateProcess は拡張子を補わないので、
    # PATHEXT を見る shutil.which で実行ファイルの場所を先に決める（doctor.py と同じ）
    exe = shutil.which(command[0])
    if exe is None:
        raise InitError(
            f"{what}のに `{command[0]}` が要るが、見つからない。`mise install` のあと `mise run init` で実行する。"
            "途中まで書き換えたファイルは `git checkout .` と `git clean -fd` で戻せる"
        )
    proc = subprocess.run([exe, *command[1:]], cwd=root, capture_output=True, check=False)
    if proc.returncode != 0:
        output = decode(proc.stdout) + decode(proc.stderr)
        raise InitError(
            f"{what}のに失敗した（{' '.join(command)}）:\n{output}"
            "途中まで書き換えたファイルは `git checkout .` と `git clean -fd` で戻せる"
        )


def decode(data: bytes) -> str:
    # 日本語版 Windows の cmd.exe やシムは UTF-8 でなく cp932 で出すことがある。
    # UTF-8 で読めなければ OS の既定の文字コードで読み、それでも読めない字は置き換える
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode(locale.getpreferredencoding(False), errors="replace")


# ---- 入口 ----


def ask(prompt: str, default: str, read: Callable[[str], str]) -> str:
    try:
        answer = read(f"{prompt} [{default}]: " if default else f"{prompt}: ").strip()
    except EOFError as e:
        raise InitError(
            "入力を読めない（端末につながっていない）。"
            "`mise run init -- --name <名前> --remove <スタック> --yes` のように引数で渡す"
        ) from e
    return answer or default


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="テンプレートを自分のプロジェクト用にする")
    parser.add_argument("--name", help="プロジェクト名（英小文字とハイフン。例: sales-etl）")
    parser.add_argument("--remove", help="外すスタック（カンマ区切り）。空なら何も外さない")
    parser.add_argument(
        "--yes", action="store_true", help="何も聞かずに実行する（--remove を省けば何も外さない）"
    )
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
            else ""
            if args.yes  # --yes は何も聞かない。--remove を省けば何も外さない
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
        "次に `mise run setup` → `mise run doctor` → `mise run check` を実行し、"
        "通ったら変更をコミットしてください（これがプロジェクトの最初のコミットになります）"
    )
    print("やり直すときは `git checkout .` と `git clean -fd` で元に戻せます")
    return 0


if __name__ == "__main__":
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
