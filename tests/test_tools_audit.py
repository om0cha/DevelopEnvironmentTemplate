"""scripts/tools_audit.py の、mise audit の結果を読んで合否を決める部分のテスト。"""

from __future__ import annotations

import json

import tools_audit as t


def vuln(tool: str, fixed: object) -> dict[str, object]:
    return {
        "tool": tool,
        "version": "1.0.0",
        "id": f"CVE-{tool}",
        "aliases": [],
        "severity": "medium",
        "cvss": None,
        "summary": "s",
        "fixed": fixed,
        "url": "u",
        "source": {"type": "mise.toml"},
    }


def test_fails_only_when_a_fix_exists() -> None:
    unfixed = json.dumps({"vulnerabilities": [vuln("python", None)], "unchecked": []})
    lines, code = t.report(t.parse(unfixed))
    assert code == 0
    assert any("修正版がまだない" in line for line in lines)

    fixable = json.dumps({"vulnerabilities": [vuln("gh", ["2.103.0"]), vuln("python", "")]})
    lines, code = t.report(t.parse(fixable))
    assert code == 1
    assert any("→ 2.103.0 で修正" in line for line in lines)


def test_no_vulnerabilities() -> None:
    lines, code = t.report(t.parse(json.dumps({"vulnerabilities": [], "unchecked": []})))
    assert (lines, code) == (["✓ 既知の脆弱性はない"], 0)
    assert t.parse("[]") == []
