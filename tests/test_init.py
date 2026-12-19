"""`mise run init`（scripts/init.py）のテスト。Issue #14 の受け入れ条件の順。

印やパッケージ名の文字列は、変数から組み立てる。init はこのリポジトリ自身も書き換えるので、
テストの中に印や `src/<旧パッケージ>/` をそのまま書くと、init のあとにテストが壊れる。
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

import init

ROOT = Path(__file__).resolve().parent.parent
OLD = "app"
START, END = init.START, init.END


def block(stack: str, *lines: str, comment: str = "#") -> list[str]:
    return [f"{comment} {START}{stack}", *lines, f"{comment} {END}{stack}"]


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


def make_repo(tmp_path: Path, files: dict[str, str]) -> Path:
    repo = tmp_path / "repo"
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "init")
    return repo


def copy_this_repo(tmp_path: Path) -> Path:
    """このリポジトリの git 管理下のファイルだけを複製し、コミットした状態にする。"""
    # まだコミットしていないファイル（init 直後の新しいパッケージなど）も含める
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    repo = tmp_path / "copy"
    for rel in filter(None, listed.split("\0")):
        src = ROOT / rel
        if src.is_file():
            dest = repo / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest)
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "copy")
    return repo


# ---- 受け入れ条件 1: 名前・パッケージの置き換えと、印の間の削除 ----


def test_strip_removes_only_the_named_stack() -> None:
    text = "\n".join(["a", *block("databricks", "x"), "b", *block("cdk", "y"), "c"]) + "\n"
    assert (
        init.strip_stacks(text, {"databricks"}, "f")
        == "\n".join(["a", "b", *block("cdk", "y"), "c"]) + "\n"
    )


def test_markers_work_with_any_comment_syntax() -> None:
    lines = [
        f"<!-- {START}databricks -->",
        "x",
        f"<!-- {END}databricks -->",
        *block("databricks", "y", comment="//"),
    ]
    assert init.strip_stacks("\n".join([*lines, "z"]), {"databricks"}, "f") == "z"


def test_check_name() -> None:
    init.check_name("sales-etl")
    for bad in ("Sales", "1etl", "sales_etl", "sales--etl", "", "-a"):
        with pytest.raises(init.InitError):
            init.check_name(bad)


def test_python_package_and_imports_are_kept() -> None:
    """ビルドしない（pyproject に [build-system] がない）ので、src/app も import app もそのまま（Issue #19）。"""
    py = "import app\nfrom app.core import f\n"
    assert init.rename_text("tests/test_x.py", py, "sales-etl") == py
    md = "| コード | `src/app/` |\n"
    assert init.rename_text("AGENTS.md", md, "sales-etl") == md


def test_rename_project_files() -> None:
    assert init.rename_text("pyproject.toml", f'[project]\nname = "{OLD}"\n', "sales-etl") == (
        '[project]\nname = "sales-etl"\n'
    )
    assert '"name": "sales-etl"' in init.rename_text(
        "package.json", '{\n  "name": "devenv-template"\n}\n', "sales-etl"
    )
    assert init.rename_text("README.md", "# DevelopEnvironmentTemplate\n\nx\n", "sales-etl") == (
        "# sales-etl\n\nx\n"
    )


def test_history_docs_are_not_rewritten() -> None:
    text = f"`src/{OLD}/` と Databricks\n"
    assert init.rename_text("docs/adr/0002-repository-layout.md", text, "sales-etl") == text
    assert init.rename_text("docs/specs/0011-x/spec.md", text, "sales-etl") == text


def test_run_on_small_repo(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path,
        {
            "pyproject.toml": "\n".join(["[project]", f'name = "{OLD}"', ""]),
            f"src/{OLD}/__init__.py": '__version__ = "0.1.0"\n',
            "tests/test_smoke.py": f"import {OLD}\n\n\ndef test() -> None:\n    assert {OLD}.__version__\n",
            "mise.toml": "\n".join(
                ["[tools]", "uv = '1'", *block("databricks", "databricks-cli = '1'"), ""]
            ),
        },
    )
    init.run(repo, "sales-etl", {"databricks"}, lock=False, sync=False)
    assert (repo / "src" / OLD / "__init__.py").is_file()
    assert not (repo / "src" / "sales_etl").exists()
    assert f"import {OLD}" in (repo / "tests" / "test_smoke.py").read_text(encoding="utf-8")
    assert 'name = "sales-etl"' in (repo / "pyproject.toml").read_text(encoding="utf-8")
    assert (repo / "mise.toml").read_text(encoding="utf-8") == "[tools]\nuv = '1'\n"


# ---- 受け入れ条件 2・3: このリポジトリの複製で、見つかったスタックを外す ----


def test_this_repo_can_drop_each_stack(tmp_path: Path) -> None:
    stacks = init.find_stacks(ROOT)
    for stack in sorted(stacks):
        repo = copy_this_repo(tmp_path / stack)
        init.run(repo, "sales-etl", {stack}, lock=False, sync=True)
        left = [
            (rel, name)
            for rel, text in init.tracked_texts(repo).items()
            for name, _, _ in init.blocks_in(text, rel)
            if init.removed(name, {stack})
        ]
        assert left == [], left
        for rel in init.GONE_AFTER.get(stack, ()):
            assert stack not in (repo / rel).read_text(encoding="utf-8"), rel
        sync = subprocess.run(
            [sys.executable, "scripts/agents_sync.py", "--check"],
            cwd=repo,
            capture_output=True,
            text=True,
        )
        assert sync.returncode == 0, sync.stdout + sync.stderr
        # 印の間を消したあとの Python が、整形と lint を通る（空行の残りや未使用の import がない）
        for args in (["format", "--check"], ["check"]):
            ruff = subprocess.run(
                [sys.executable, "-m", "ruff", *args, "--no-cache", "scripts", "tests", "src"],
                cwd=repo,
                capture_output=True,
                text=True,
            )
            assert ruff.returncode == 0, ruff.stdout + ruff.stderr
        yaml = subprocess.run(
            [sys.executable, "-m", "yamllint", "-f", "parsable", "--strict", "."],
            cwd=repo,
            capture_output=True,
            text=True,
        )
        assert yaml.returncode == 0, yaml.stdout + yaml.stderr


def test_history_docs_are_not_scanned_for_markers(tmp_path: Path) -> None:
    """spec や ADR が印を説明のために書いても、印として扱わない。"""
    repo = make_repo(tmp_path, {"docs/specs/0001-x/spec.md": f"`{START}cdk` と書く\n"})
    assert init.find_stacks(repo) == set()


def test_this_repo_markers_are_well_formed() -> None:
    init.find_stacks(ROOT)  # 壊れた印があれば InitError


# ---- 受け入れ条件 5: 非対話 ----


def test_noninteractive_does_not_ask(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = make_repo(tmp_path, {"mise.toml": "\n".join(block("databricks", "x")) + "\n"})

    def no_input(prompt: str = "") -> str:
        raise AssertionError(f"聞かないはず: {prompt}")

    monkeypatch.setattr("builtins.input", no_input)
    code = init.main(
        [
            "--root",
            str(repo),
            "--name",
            "sales-etl",
            "--remove",
            "databricks",
            "--yes",
            "--no-lock",
            "--no-sync",
        ]
    )
    assert code == 0
    assert (repo / "mise.toml").read_text(encoding="utf-8") == ""


def test_yes_without_remove_keeps_every_stack(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--yes は「何も聞かない」。--remove を省いたら何も外さない（CI の init (windows) で聞き返して落ちた）。"""
    repo = make_repo(tmp_path, {"mise.toml": "\n".join(block("databricks", "x")) + "\n"})

    def no_input(prompt: str = "") -> str:
        raise AssertionError(f"聞かないはず: {prompt}")

    monkeypatch.setattr("builtins.input", no_input)
    args = ["--root", str(repo), "--name", "sales-etl", "--yes", "--no-lock", "--no-sync"]
    assert init.main(args) == 0
    assert "x" in (repo / "mise.toml").read_text(encoding="utf-8")


def test_interactive_asks_two_things(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = make_repo(tmp_path, {"mise.toml": "\n".join(["a", *block("databricks", "x")]) + "\n"})
    answers = iter(["sales-etl", "databricks", "y"])
    asked: list[str] = []

    def fake_input(prompt: str = "") -> str:
        asked.append(prompt)
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)
    assert init.main(["--root", str(repo), "--no-lock", "--no-sync"]) == 0
    assert len(asked) == 3  # 名前・外すスタック・確認
    assert (repo / "mise.toml").read_text(encoding="utf-8") == "a\n"


# ---- 受け入れ条件 6・7: 壊れた印、知らないスタック ----


def test_unclosed_marker_fails_without_writing(tmp_path: Path) -> None:
    good = "\n".join(block("databricks", "x")) + "\n"
    broken = "\n".join(["a", f"# {START}databricks", "b"]) + "\n"
    repo = make_repo(tmp_path, {"a.toml": good, "b.toml": broken})
    with pytest.raises(init.InitError) as e:
        init.run(repo, "sales-etl", {"databricks"}, lock=False, sync=False)
    assert "b.toml:2" in str(e.value)
    assert (repo / "a.toml").read_text(encoding="utf-8") == good


def test_mismatched_and_nested_markers_fail() -> None:
    with pytest.raises(init.InitError):
        init.blocks_in("\n".join([f"# {START}a", f"# {END}b"]), "f")
    with pytest.raises(init.InitError):
        init.blocks_in("\n".join([f"# {START}a", f"# {START}b", f"# {END}b", f"# {END}a"]), "f")
    with pytest.raises(init.InitError):
        init.blocks_in(f"# {END}a", "f")


def test_unknown_stack_lists_known(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, {"a.toml": "\n".join(block("databricks", "x")) + "\n"})
    with pytest.raises(init.InitError) as e:
        init.run(repo, "sales-etl", {"dbx"}, lock=False, sync=False)
    assert "databricks" in str(e.value)


# ---- 追加: 未コミットの変更があると止まる ----


def test_dirty_tree_stops(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, {"a.toml": "x\n"})
    (repo / "a.toml").write_text("y\n", encoding="utf-8")
    with pytest.raises(init.InitError) as e:
        init.run(repo, "sales-etl", set(), lock=False, sync=False)
    assert "コミット" in str(e.value)


def test_settings_json_is_generated() -> None:
    """GONE_AFTER に挙げたファイルが実在する（名前の打ち間違いで検査が空振りしないように）。"""
    for files in init.GONE_AFTER.values():
        for rel in files:
            assert (ROOT / rel).is_file(), rel
    json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))


# ---- P6 後半: 複数スタックの印、1 行の印、stacks.toml、template ----


def test_multi_stack_block_needs_all_stacks_removed() -> None:
    text = "\n".join(["a", *block("cdk,cfn", "lint"), "b"]) + "\n"
    assert init.strip_stacks(text, {"cdk"}, "f") == text
    assert init.strip_stacks(text, {"cfn"}, "f") == text
    assert init.strip_stacks(text, {"cdk", "cfn"}, "f") == "a\nb\n"


def test_line_marker_drops_only_that_line() -> None:
    line = f"| CDK | `infra/cdk/` | <!-- {init.LINE}cdk -->"
    text = "\n".join(["| a | b |", line, "| c | d |"]) + "\n"
    assert init.strip_stacks(text, {"cdk"}, "f") == "| a | b |\n| c | d |\n"
    assert init.strip_stacks(text, {"cfn"}, "f") == text


def test_template_blocks_are_always_removed(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, {"a.py": "\n".join(["x = 1", *block("template", "y = 2")]) + "\n"})
    init.run(repo, "sales-etl", set(), lock=False, sync=False)
    assert (repo / "a.py").read_text(encoding="utf-8") == "x = 1\n"


def test_template_cannot_be_chosen(tmp_path: Path) -> None:
    repo = make_repo(tmp_path, {"a.py": "\n".join(block("template", "y = 2")) + "\n"})
    with pytest.raises(init.InitError):
        init.run(repo, "sales-etl", {"template"}, lock=False, sync=False)


def stacks_toml(*tables: tuple[str, list[str]]) -> str:
    lines: list[str] = []
    for name, paths in tables:
        listed = ", ".join(f'"{p}"' for p in paths)
        lines += block(name, f'["{name}"]', f"paths = [{listed}]")
    return "\n".join(lines) + "\n"


def test_stacks_toml_removes_paths(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path,
        {
            "stacks.toml": stacks_toml(
                ("cdk", ["infra/cdk", ".github/workflows/deploy.yml"]),
                ("cdk,cfn", [".cfnlintrc.yaml"]),
            ),
            "infra/cdk/bin/app.ts": "x\n",
            ".github/workflows/deploy.yml": "x\n",
            ".cfnlintrc.yaml": "x\n",
        },
    )
    init.run(repo, "sales-etl", {"cdk"}, lock=False, sync=False)
    assert not (repo / "infra" / "cdk").exists()
    assert not (repo / ".github" / "workflows" / "deploy.yml").exists()
    assert (repo / ".cfnlintrc.yaml").exists()
    assert "infra/cdk" not in (repo / "stacks.toml").read_text(encoding="utf-8")


def test_stacks_toml_stack_counts_as_known(tmp_path: Path) -> None:
    repo = make_repo(
        tmp_path, {"stacks.toml": stacks_toml(("cfn", ["infra/cfn"])), "infra/cfn/a.yaml": "x\n"}
    )
    assert init.find_stacks(repo) == {"cfn"}


@pytest.mark.parametrize("bad", ["infra/none", "../outside", "/etc/passwd"])
def test_stacks_toml_bad_path_fails_without_writing(tmp_path: Path, bad: str) -> None:
    other = "\n".join(["a", *block("cdk", "b")]) + "\n"
    repo = make_repo(tmp_path, {"stacks.toml": stacks_toml(("cdk", [bad])), "a.txt": other})
    with pytest.raises(init.InitError) as e:
        init.run(repo, "sales-etl", {"cdk"}, lock=False, sync=False)
    assert bad in str(e.value)
    assert (repo / "a.txt").read_text(encoding="utf-8") == other


# >>> stack:template
# テンプレートでだけ成り立つ（派生リポジトリでは init がこのテストを消す）
def test_github_settings_is_template_only_before_init(tmp_path: Path) -> None:
    def shown(root: Path) -> str:
        proc = subprocess.run(
            [sys.executable, "-c", "import github_settings as g; print('\\n'.join(g.plan('o/r')))"],
            cwd=root / "scripts",
            capture_output=True,
            text=True,
            check=True,
        )
        return proc.stdout

    assert "is_template = true" in shown(ROOT)
    repo = copy_this_repo(tmp_path)
    init.run(repo, "sales-etl", set(), lock=False, sync=True)
    assert "is_template" not in shown(repo)


# <<< stack:template


def test_strip_leaves_no_extra_blank_lines() -> None:
    middle = "\n".join(["a", "", *block("x", "b"), "", "c"]) + "\n"
    assert init.strip_stacks(middle, {"x"}, "f") == "a\n\nc\n"
    head = "\n".join([*block("x", "b"), "", "c"]) + "\n"
    assert init.strip_stacks(head, {"x"}, "f") == "c\n"
    tail = "\n".join(["a", "", *block("x", "b")]) + "\n"
    assert init.strip_stacks(tail, {"x"}, "f") == "a\n"
    two = "\n".join(["a", "", *block("x", "b"), "", *block("y", "c")]) + "\n"
    assert init.strip_stacks(two, {"x", "y"}, "f") == "a\n"


def test_mise_init_task_is_interactive() -> None:
    """mise は既定ではタスクに端末の入力をつながない。つながないと質問で EOFError になる（Windows で発生）。"""
    tasks = tomllib.loads((ROOT / "mise.toml").read_text(encoding="utf-8"))["tasks"]
    assert tasks["init"].get("interactive") is True


def test_no_terminal_input_gives_hint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = make_repo(tmp_path, {"a.toml": "x\n"})

    def eof(prompt: str = "") -> str:
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    assert init.main(["--root", str(repo), "--no-lock", "--no-sync"]) == 1


def test_step_resolves_commands_like_windows_shims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Windows の pnpm は pnpm.cmd。名前のまま CreateProcess に渡すと FileNotFoundError になった。"""
    seen: list[list[str]] = []

    class Done:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(command: list[str], **_: object) -> Done:
        seen.append(command)
        return Done()

    def which(name: str) -> str:
        return rf"C:\tools\{name}.CMD"

    monkeypatch.setattr(init.shutil, "which", which)
    monkeypatch.setattr(init.subprocess, "run", fake_run)
    init.step(tmp_path, ["pnpm", "install", "--lockfile-only"], "x")
    assert seen == [[r"C:\tools\pnpm.CMD", "install", "--lockfile-only"]]


def test_step_missing_command_gives_hint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def which(name: str) -> None:
        return None

    monkeypatch.setattr(init.shutil, "which", which)
    with pytest.raises(init.InitError) as e:
        init.step(tmp_path, ["pnpm", "install"], "x")
    assert "mise install" in str(e.value)


def test_step_failure_shows_non_utf8_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """日本語版 Windows では失敗時の出力が cp932 で、UTF-8 で読もうとして落ち、原因が None になった。"""
    message = "指定されたパスが見つかりません。"

    class Failed:
        returncode = 1
        stdout = b""
        stderr = message.encode("cp932")

    def fake_run(command: list[str], **_: object) -> Failed:
        return Failed()

    def which(name: str) -> str:
        return name

    def cp932(_: bool) -> str:
        return "cp932"

    monkeypatch.setattr(init.shutil, "which", which)
    monkeypatch.setattr(init.subprocess, "run", fake_run)
    monkeypatch.setattr(init.locale, "getpreferredencoding", cp932)
    with pytest.raises(init.InitError) as e:
        init.step(tmp_path, ["pnpm", "install"], "x")
    assert message in str(e.value)
    assert "git checkout ." in str(e.value)


def test_decode_keeps_utf8() -> None:
    assert init.decode("ロック".encode()) == "ロック"


def test_template_python_code_is_not_built() -> None:
    """init が src/app を変えなくてよい前提（Issue #19）。ビルドすると uv_build が name と同じフォルダを探す。"""
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert "build-system" not in pyproject
    assert pyproject["tool"]["uv"]["package"] is False
    assert "src" in pyproject["tool"]["pytest"]["ini_options"]["pythonpath"]


def test_rename_handles_crlf() -> None:
    """Windows で git の autocrlf により CRLF で取り出したファイルでも名前を入れる（CI の init (windows) で落ちた）。"""
    assert init.rename_text("pyproject.toml", f'[project]\r\nname = "{OLD}"\r\n', "sales-etl") == (
        '[project]\r\nname = "sales-etl"\r\n'
    )
    assert init.rename_text(
        "README.md", "# DevelopEnvironmentTemplate\r\n\r\nx\r\n", "sales-etl"
    ) == ("# sales-etl\r\n\r\nx\r\n")


def test_strip_stacks_handles_crlf() -> None:
    text = "\r\n".join(["a", *block("databricks", "x"), "b", ""])
    assert init.strip_stacks(text, {"databricks"}, "f") == "a\r\nb\r\n"
