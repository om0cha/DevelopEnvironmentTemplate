"""デジタル庁「AI 駆動開発実践ガイドブック」に合わせた設定のテスト（#28）。"""

from __future__ import annotations

import fnmatch
import json
import tomllib
from pathlib import Path
from typing import Any, cast

import yaml

import github_settings as gs

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def claude_permissions() -> dict[str, Any]:
    return cast("dict[str, Any]", json.loads(read(".claude/settings.json"))["permissions"])


def test_agents_md_has_stop_conditions() -> None:
    text = read("AGENTS.md")
    assert "## 作業を止める条件" in text
    section = text.split("## 作業を止める条件", 1)[1].split("\n## ", 1)[0]
    for word in ("2 回", "仕様", "本番", "期待値"):
        assert word in section, word
    assert len(text.splitlines()) <= 110


def test_claude_cannot_enter_bypass_mode() -> None:
    assert claude_permissions()["disableBypassPermissionsMode"] == "disable"


ENV_FILES = (".env.development", ".env.staging", ".env.production", ".env.test")


def test_claude_denies_secret_reads() -> None:
    deny = claude_permissions()["deny"]
    rules = [f"Read(./{name})" for name in ENV_FILES]
    rules += ["Read(./secrets/**)", "Read(~/.aws/**)", "Read(~/.ssh/**)"]
    for rule in rules:
        assert rule in deny, rule


def test_claude_can_read_env_example() -> None:
    # deny は allow より先に効き、穴を開けられない。.env.example に当たる Read の deny を置かない
    reads = [r[len("Read(") : -1] for r in claude_permissions()["deny"] if r.startswith("Read(")]
    assert not [r for r in reads if fnmatch.fnmatch("./.env.example", r)]


def test_codex_denies_home_credentials() -> None:
    config = tomllib.loads(read(".codex/config.toml"))
    filesystem = config["permissions"]["template-dev"]["filesystem"]
    assert filesystem["~/.aws"] == "deny"
    assert filesystem["~/.ssh"] == "deny"


def test_ruleset_blocks_codeql_alerts_on_public_repos() -> None:
    rules = gs.ruleset(public=True)["rules"]
    scanning = [r for r in rules if r["type"] == "code_scanning"]
    assert len(scanning) == 1
    tools = scanning[0]["parameters"]["code_scanning_tools"]
    assert tools == [
        {
            "tool": "CodeQL",
            "security_alerts_threshold": "high_or_higher",
            "alerts_threshold": "errors",
        }
    ]
    assert not [r for r in gs.ruleset(public=False)["rules"] if r["type"] == "code_scanning"]


def test_review_viewpoints_file() -> None:
    text = read("docs/review/viewpoints.md")
    for heading in ("## システム開発共通", "## クラウド", "## データ管理"):
        assert heading in text, heading
    assert "該当しない観点は書かない" in text


def test_reviewers_read_the_viewpoints_file() -> None:
    assert "docs/review/viewpoints.md" in read(".claude/agents/reviewer.md")
    assert "docs/review/viewpoints.md" in read(".github/workflows/codex-review.yml")


def test_dependency_review_denies_copyleft_and_comments() -> None:
    workflow = yaml.safe_load(read(".github/workflows/dependency-review.yml"))
    job = workflow["jobs"]["dependency-review"]
    step = next(s for s in job["steps"] if "dependency-review-action" in s.get("uses", ""))
    denied = {x.strip() for x in step["with"]["deny-licenses"].split(",")}
    assert denied >= {
        "GPL-2.0-only",
        "GPL-2.0-or-later",
        "GPL-3.0-only",
        "GPL-3.0-or-later",
        "AGPL-3.0-only",
        "AGPL-3.0-or-later",
        "SSPL-1.0",
    }
    assert step["with"]["comment-summary-in-pr"] == "always"
    assert job["permissions"]["pull-requests"] == "write"
