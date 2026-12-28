"""エージェント層の補助スクリプト（hooks・スキル同期・スキル評価）の純粋な部分のテスト。"""

from __future__ import annotations

import importlib.util
import json
import platform
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


hooks = load("agent_hooks")
sync = load("agents_sync")
evals = load("skills_eval")


# ---- guard-secrets ----


@pytest.mark.parametrize(
    "text",
    [
        ".env",
        "cat .env",
        "/repo/.env",
        "grep KEY ./.env.local",
        "vim mise.local.toml",
        'sh -c "cat .env"',
        # ホームの認証情報（ガイドブック 2.3.2、ADR-0018）
        "cat ~/.aws/config",
        "ls -la ~/.aws",
        "cat $HOME/.aws/sso/cache/abc.json",
        "type %USERPROFILE%\\.aws\\credentials",
        r"Get-Content C:\Users\me\.ssh\id_ed25519",
        "/Users/me/.ssh/id_rsa",
        "cp ~/.ssh/config /tmp/x",
    ],
)
def test_secret_files_are_detected(text: str) -> None:
    assert hooks.mentions_secret_file(text)


@pytest.mark.parametrize(
    "text",
    [
        "cat .env.example",
        "mise.local.toml.example",
        "ls",
        "src/app/envelope.py",
        "docs/.environment.md",
        # AWS CLI や SAM の通常の使い方は止めない
        "aws s3 ls --profile devenv-dev",
        "mise run cdk -- diff",
        "sam build --build-dir .aws-sam/build",
        "ssh-keygen -l -f key.pub",
    ],
)
def test_examples_and_lookalikes_are_allowed(text: str) -> None:
    assert not hooks.mentions_secret_file(text)


def test_guard_denies_read_of_env() -> None:
    decision = hooks.guard_decision({"tool_name": "Read", "tool_input": {"file_path": "/r/.env"}})
    assert decision is not None
    assert decision["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert (
        hooks.guard_decision({"tool_name": "Read", "tool_input": {"file_path": "/r/README.md"}})
        is None
    )


def test_guard_denies_bash_read_of_home_credentials() -> None:
    event = {"tool_name": "Bash", "tool_input": {"command": "cat ~/.aws/sso/cache/x.json"}}
    decision = hooks.guard_decision(event)
    assert decision is not None
    assert ".aws" in decision["hookSpecificOutput"]["permissionDecisionReason"]


# ---- log-skill / usage-report ----


def test_skill_name_from_tool_call_and_slash_command() -> None:
    assert hooks.skill_name({"tool_input": {"skill": "spec"}}) == "spec"
    assert hooks.skill_name({"command_name": "/retro now"}) == "retro"
    assert hooks.skill_name({"tool_input": {}}) is None


def test_usage_counts_only_recent_records(tmp_path: Path) -> None:
    now = datetime(2026, 12, 17, tzinfo=UTC)
    log = tmp_path / "usage.jsonl"
    rows = [
        {"ts": now.isoformat(), "skill": "spec"},
        {"ts": (now - timedelta(days=200)).isoformat(), "skill": "spec"},
        {"ts": now.isoformat(), "skill": "tdd"},
    ]
    log.write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n", encoding="utf-8")
    counts = hooks.load_usage(log, now - timedelta(days=90))
    assert counts == {"spec": 1, "tdd": 1}


# ---- agents:sync ----


def test_frontmatter_reads_single_line_fields() -> None:
    text = "---\nname: spec\ndescription: 仕様を書く\n---\n# body\n"
    assert sync.frontmatter(text) == {"name": "spec", "description": "仕様を書く"}
    assert sync.frontmatter("# no frontmatter") == {}


def test_check_skill_reports_missing_critical(tmp_path: Path) -> None:
    skill = tmp_path / "demo"
    (skill / "evals").mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: demo\ndescription: d\n---\n", encoding="utf-8")
    cases = {"cases": [{"id": "a", "prompt": "p", "criteria": ["ふつうの基準"]}]}
    (skill / "evals" / "evals.json").write_text(json.dumps(cases), encoding="utf-8")
    problems = sync.check_skill(skill)
    assert any("[critical]" in p for p in problems)


def test_repository_skills_are_valid_and_synced() -> None:
    root = SCRIPTS.parent
    for skill_dir in sorted((root / ".agents" / "skills").iterdir()):
        assert sync.check_skill(skill_dir) == []


# ---- skills:eval ----


def test_parse_claude_output() -> None:
    def said(*blocks: dict[str, str]) -> dict[str, object]:
        return {"type": "assistant", "message": {"content": list(blocks)}}

    events = [
        {"type": "system", "subtype": "init"},
        said({"type": "text", "text": "要件の整理"}, {"type": "tool_use", "name": "Write"}),
        said({"type": "text", "text": "承認をお願いします"}),
        said({"type": "text", "text": ""}),
        {
            "type": "result",
            "result": "",
            "is_error": False,
            "usage": {"input_tokens": 10, "cache_read_input_tokens": 5, "output_tokens": 3},
        },
    ]
    out = evals.parse_claude_output("\n".join(json.dumps(e) for e in events))
    assert (out.text, out.input_tokens, out.output_tokens, out.ok) == ("", 15, 3, True)
    # 最後の発言が空でも、途中で人に伝えたことは採点に渡る
    assert out.transcript == "要件の整理\n\n承認をお願いします"
    assert not evals.parse_claude_output("not json").ok


def test_parse_codex_output() -> None:
    lines = [
        {"type": "item.completed", "item": {"type": "agent_message", "text": "first"}},
        {"type": "item.completed", "item": {"type": "agent_message", "text": "final"}},
        {"type": "turn.completed", "usage": {"input_tokens": 7, "output_tokens": 2}},
    ]
    out = evals.parse_codex_output("\n".join(json.dumps(x) for x in lines))
    assert (out.text, out.input_tokens, out.output_tokens, out.ok) == ("final", 7, 2, True)
    assert out.transcript == "first\n\nfinal"


def test_judgement_and_score() -> None:
    criteria = ["[critical] A", "B", "[critical] C"]
    text = (
        'ok: {"results": [{"index": 0, "pass": true, "reason": "r"}, {"index": 1, "pass": true}]}'
    )
    judgements = evals.parse_judgement(text, criteria)
    assert [j["pass"] for j in judgements] == [True, True, False]
    passed, ratio = evals.score(judgements)
    assert not passed
    assert ratio == pytest.approx(2 / 3)
    assert evals.score(
        evals.parse_judgement(
            '{"results": [{"index": 0, "pass": true}, {"index": 2, "pass": true}]}', criteria
        )
    )[0]


# ---- doctor: Codex の trust ----

doctor = load("doctor")


def test_codex_trust_detection(tmp_path: Path) -> None:
    project = tmp_path / "repo"
    project.mkdir()
    trusted = f'[projects."{project.as_posix()}"]\ntrust_level = "trusted"\n'
    assert doctor.codex_trusted(trusted, project)
    assert not doctor.codex_trusted(trusted.replace("trusted", "untrusted"), project)
    assert not doctor.codex_trusted("", project)
    assert not doctor.codex_trusted("not = [toml", project)


@pytest.mark.parametrize(
    ("arn", "broad"),
    [
        ("arn:aws:sts::123456789012:assumed-role/AWSReservedSSO_ReadOnlyAccess_0a1b/alice", False),
        (
            "arn:aws:sts::123456789012:assumed-role/AWSReservedSSO_AdministratorAccess_9f/alice",
            True,
        ),
        ("arn:aws:sts::123456789012:assumed-role/PowerUser/bob", True),
        ("arn:aws:iam::123456789012:root", True),
    ],
)
def test_broad_role_detection(arn: str, broad: bool) -> None:
    assert doctor.is_broad_role(arn) is broad


# ---- agent policy ----

policy = load("agent_policy")


def test_policy_expands_alternatives() -> None:
    rule = policy.Rule(["git", "push", ["--force", "-f"]], "forbidden", "")
    assert rule.commands() == [["git", "push", "--force"], ["git", "push", "-f"]]


def test_policy_renders_both_harnesses() -> None:
    p = policy.Policy(
        [policy.Rule(["cdk", ["deploy", "destroy"]], "forbidden", "CI で行う")],
        ["Bash(aws * delete-*)"],
    )
    entries = policy.claude_entries(p)
    assert "Bash(cdk deploy *)" in entries["deny"]
    assert "Bash(aws * delete-*)" in entries["deny"]
    settings = policy.merged_settings({"permissions": {"deny": ["Read(./.env)", "Bash(old)"]}}, p)
    assert "Read(./.env)" in settings["permissions"]["deny"]
    assert "Bash(old)" not in settings["permissions"]["deny"]
    rules = policy.render_codex(p)
    assert 'pattern = ["cdk", ["deploy", "destroy"]]' in rules
    assert 'decision = "forbidden"' in rules


def test_repository_policy_is_in_sync() -> None:
    assert policy.problems() == []


def test_policy_writes_lf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Windows の write_text は既定で CRLF にする。生成物も改行は LF に固定する。"""
    settings = tmp_path / "settings.json"
    settings.write_bytes(policy.CLAUDE_SETTINGS.read_bytes())
    rules = tmp_path / "rules" / "default.rules"
    monkeypatch.setattr(policy, "CLAUDE_SETTINGS", settings)
    monkeypatch.setattr(policy, "CODEX_RULES", rules)
    policy.write()
    for path in (settings, rules):
        assert b"\n" in path.read_bytes()
        assert b"\r\n" not in path.read_bytes()


# ---- github:settings ----

gh_settings = load("github_settings")


def test_ruleset_requires_checks_but_not_macos() -> None:
    rules = {r["type"]: r for r in gh_settings.ruleset()["rules"]}
    checks = [
        c["context"]
        for c in rules["required_status_checks"]["parameters"]["required_status_checks"]
    ]
    assert "bootstrap (ubuntu-latest)" in checks
    assert "bootstrap (windows-latest)" in checks
    assert not any("macos" in c for c in checks)
    assert rules["pull_request"]["parameters"]["allowed_merge_methods"] == ["squash"]
    assert "non_fast_forward" in rules


def test_pre_commit_hook_follows_hooks_path(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert doctor.pre_commit_hook(tmp_path) == tmp_path / ".git" / "hooks" / "pre-commit"
    subprocess.run(["git", "-C", str(tmp_path), "config", "core.hooksPath", "custom"], check=True)
    assert doctor.pre_commit_hook(tmp_path) == tmp_path / "custom" / "pre-commit"


def test_pre_commit_installed_accepts_config_hooks(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert not doctor.pre_commit_installed(tmp_path)
    git = ["git", "-C", str(tmp_path), "config"]
    subprocess.run([*git, "hook.prek-pre-commit.event", "pre-commit"], check=True)
    assert doctor.pre_commit_installed(tmp_path)


def test_labels_cover_issue_templates_and_pr_check() -> None:
    root = SCRIPTS.parent / ".github" / "ISSUE_TEMPLATE"
    used = set[str]()
    for form in root.glob("*.yml"):
        for line in form.read_text(encoding="utf-8").splitlines():
            if line.startswith("labels:"):
                used |= {x.strip() for x in line.split("[", 1)[1].rstrip("]").split(",")}
    assert used <= set(gh_settings.LABELS)
    assert "no-issue" in gh_settings.LABELS
    assert "pr-check" in gh_settings.REQUIRED_CHECKS


def test_stop_decision_retries_up_to_three_times() -> None:
    assert hooks.stop_decision(True, "", 2) == (None, 0)
    attempts = 0
    for n in range(1, hooks.MAX_STOP_RETRIES + 1):
        decision, attempts = hooks.stop_decision(False, "✗ ruff-lint", attempts)
        assert decision is not None and decision["decision"] == "block"
        assert f"{n}/{hooks.MAX_STOP_RETRIES}" in decision["reason"]
        assert "✗ ruff-lint" in decision["reason"]
    decision, attempts = hooks.stop_decision(False, "✗ ruff-lint", attempts)
    assert decision is not None and "decision" not in decision
    assert "人に渡します" in decision["systemMessage"]
    assert attempts == 0


def test_stop_decision_keeps_only_the_tail_of_long_output() -> None:
    decision, _ = hooks.stop_decision(False, "x" * 10_000 + "END", 0)
    assert decision is not None and decision["reason"].endswith("END")
    assert len(decision["reason"]) < hooks.MAX_REASON_CHARS + 200


# ---- doctor: .venv の Python ----


def test_venv_python_version_asks_the_interpreter(tmp_path: Path) -> None:
    """uv の pyvenv.cfg は版を "3.12" と略すことがあるので、.venv の Python に聞く。"""
    venv = tmp_path / ".venv"
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
    assert doctor.venv_python_version(venv) == platform.python_version()
    assert doctor.venv_python_version(tmp_path / "none") is None


def test_doctor_reports_venv_python_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """uv が mise の 3.12.16 でなく、uv が自分で入れた 3.12.7 で .venv を作ったことがあった。"""
    (tmp_path / ".venv").mkdir()
    (tmp_path / "node_modules").mkdir()
    monkeypatch.setattr(doctor, "ROOT", tmp_path)
    versions = {"venv": "3.12.7", "mise": "3.12.16"}

    def venv_python(_: Path) -> str:
        return versions["venv"]

    def mise_python() -> str:
        return versions["mise"]

    monkeypatch.setattr(doctor, "venv_python_version", venv_python)
    monkeypatch.setattr(doctor, "mise_python_version", mise_python)
    report = doctor.Report(errors=[], warnings=[])
    doctor.check_setup(report)
    assert len(report.errors) == 1
    assert "3.12.7" in report.errors[0] and "3.12.16" in report.errors[0]

    versions["venv"] = "3.12.16"
    report = doctor.Report(errors=[], warnings=[])
    doctor.check_setup(report)
    assert report.errors == []


def test_workflow_token_defaults_to_read_and_cannot_approve() -> None:
    assert gh_settings.WORKFLOW_PERMISSIONS == {
        "default_workflow_permissions": "read",
        "can_approve_pull_request_reviews": False,
    }


def test_public_repo_limits_outsiders() -> None:
    assert gh_settings.FORK_PR_APPROVAL["approval_policy"] == "all_external_contributors"
    assert gh_settings.INTERACTION_LIMIT == {"limit": "collaborators_only", "expiry": "six_months"}
    public = "\n".join(gh_settings.plan("o/r", public=True))
    private = "\n".join(gh_settings.plan("o/r", public=False))
    assert "interaction-limits" in public and "fork-pr-contributor-approval" in public
    assert "interaction-limits" not in private and "fork-pr-contributor-approval" not in private
    assert "actions/permissions/workflow" in private


def test_claude_workflow_ignores_collaborators() -> None:
    text = (SCRIPTS.parent / ".github" / "workflows" / "claude.yml").read_text(encoding="utf-8")
    assert """fromJSON('["OWNER", "MEMBER"]')""" in text
    assert '"COLLABORATOR"' not in text
