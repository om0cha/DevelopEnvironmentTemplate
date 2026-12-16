"""scripts/check.py の純粋な部分（ファイルの振り分けと抜粋）のテスト。"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def load_check() -> ModuleType:
    path = Path(__file__).resolve().parent.parent / "scripts" / "check.py"
    spec = importlib.util.spec_from_file_location("check_runner", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_runner"] = module
    spec.loader.exec_module(module)
    return module


check = load_check()


def test_matches_by_file_name_and_path() -> None:
    assert check.matches("src/app/__init__.py", ("*.py",))
    assert check.matches("pyproject.toml", ("*.py", "pyproject.toml"))
    assert check.matches("infra/cdk/lib/base-stack.ts", ("infra/cdk/*",))
    assert not check.matches("docs/README.md", ("*.py", "infra/cdk/*"))


def test_excerpt_drops_decoration_and_truncates() -> None:
    output = "\x1b[31merror\x1b[0m: one\n\n━━━━━━\n" + "\n".join(f"line {i}" for i in range(30))
    lines = check.excerpt_of(output)
    assert lines[0] == "error: one"
    assert "━━━━━━" not in lines
    assert len(lines) == check.EXCERPT_LINES + 1
    assert lines[-1].startswith("... ほか")


def test_step_names_are_unique() -> None:
    names = [s.name for s in check.steps()]
    assert len(names) == len(set(names))
