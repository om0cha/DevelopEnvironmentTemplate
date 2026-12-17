"""scripts/tools_outdated.py の、mise の出力を読んで Issue 本文を作る部分のテスト。"""

from __future__ import annotations

import json

import tools_outdated as t


def entry(
    name: str, requested: str, current: str, latest: str, bump: str | None
) -> dict[str, object]:
    return {
        "name": name,
        "requested": requested,
        "current": current,
        "latest": latest,
        "bump": bump,
        "source": {"type": "mise.toml", "path": "/r/mise.toml"},
    }


def test_parse_prefers_bump_and_skips_held_and_current() -> None:
    raw = json.dumps(
        {
            "uv": entry("uv", "0.13.16", "0.13.16", "0.13.16", "0.14.2"),
            "python": entry("python", "3.12", "3.12.12", "3.12.12", "3.14.2"),
            "gh": entry("gh", "2.102.0", "2.102.0", "2.102.0", None),
            "node": entry("node", "24", "24.1.0", "24.3.0", None),
        }
    )
    items = t.parse(raw)
    assert [(o.name, o.newest) for o in items] == [("node", "24.3.0"), ("uv", "0.14.2")]


def test_parse_handles_empty_and_list() -> None:
    assert t.parse("") == []
    assert t.parse("{}") == []
    raw = json.dumps([entry("gh", "2.102.0", "2.102.0", "2.102.0", "2.110.0")])
    assert [o.name for o in t.parse(raw)] == ["gh"]


def test_render_lists_each_tool() -> None:
    body = t.render([t.Outdated("uv", "0.13.16", "0.13.16", "0.14.2")])
    assert "| uv | 0.13.16 | 0.13.16 | 0.14.2 |" in body
    assert "mise-audit.yml" in body
