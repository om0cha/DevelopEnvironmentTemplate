"""GitHub リポジトリの設定（セキュリティ機能・マージ方法・main のルールセット・ラベル）をそろえる（ADR-0013）。

Public のリポジトリでは、変更できる人を持ち主と collaborator に絞る設定も入れる（ADR-0017）。

`mise run github:settings` は、何を変えるかを表示するだけ。
`mise run github:settings -- --apply` で、人が自分の gh の認証で適用する（リポジトリの管理者権限が要る）。
何度実行しても同じ結果になる。エージェントには実行させない（リポジトリ設定は人が変える）。
Dependency graph だけは REST API で切り替えられないので、Settings → Advanced Security で有効にする。
"""

from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
import sys
from collections.abc import Sequence
from typing import Any, cast

RULESET_NAME = "main"

# マージに必須とするチェック。macOS はランナー不足で起動しないことがあるため外す（PR では動き、結果は見える）
REQUIRED_CHECKS = [
    "bootstrap (ubuntu-latest)",
    "bootstrap (windows-latest)",
    # >>> stack:template
    # テンプレートから外し方ごとに作ったリポジトリで check が通るか（.github/workflows/bootstrap.yml）
    "init (without databricks)",
    "init (without cdk)",
    "init (without cfn)",
    "init (without databricks,cdk,cfn)",
    "init (windows)",
    # <<< stack:template
    "dependency-review",
    "codeql (python)",
    "codeql (javascript-typescript)",
    "codeql (actions)",
    "pr-check",
]

# >>> stack:cdk
# deploy.yml が使う environment。main からの実行だけを許す（承認者は Settings → Environments で人が足す）
DEPLOY_ENVIRONMENT = "dev"
# <<< stack:cdk

# Issue テンプレートと pr-check が使うラベル（名前: (色, 説明)）。既にあれば色と説明をそろえる
LABELS: dict[str, tuple[str, str]] = {
    "feature": ("1d76db", "機能・振る舞いの変更（spec を書く）"),
    "bug": ("d73a4a", "期待と違う動き（再現するテストを先に書く）"),
    "chore": ("cfd3d7", "小さな変更"),
    "no-spec": ("fef2c0", "spec（docs/specs/）を省く小さな変更"),
    "no-issue": ("fef2c0", "Issue のない PR（誤字修正など）。pr-check の Issue の検査を外す"),
}

REPO_SETTINGS: dict[str, Any] = {
    "allow_squash_merge": True,
    "allow_merge_commit": False,
    "allow_rebase_merge": False,
    "delete_branch_on_merge": True,
    "squash_merge_commit_title": "PR_TITLE",
    "squash_merge_commit_message": "PR_BODY",
    # >>> stack:template
    # 「Use this template」で新しいリポジトリを作れるようにする。派生リポジトリでは init がこの行を消す
    "is_template": True,
    # <<< stack:template
    "security_and_analysis": {
        "secret_scanning": {"status": "enabled"},
        "secret_scanning_push_protection": {"status": "enabled"},
    },
}

# PUT するだけで有効になる機能
ENABLE_ENDPOINTS = {
    "vulnerability-alerts": "Dependabot alerts",
    "automated-security-fixes": "Dependabot security updates",
    "private-vulnerability-reporting": "Private vulnerability reporting",
}


# GITHUB_TOKEN の既定を読み取りにし、Actions に PR を承認させない。必要な権限は workflow ごとに書く
WORKFLOW_PERMISSIONS: dict[str, Any] = {
    "default_workflow_permissions": "read",
    "can_approve_pull_request_reviews": False,
}

# ---- Public のときだけ（ADR-0017）----
# collaborator 以外の PR を、持ち主が承認するまでワークフローで動かさない（初めての人だけ、が GitHub の既定）
FORK_PR_APPROVAL = {"approval_policy": "all_external_contributors"}
# collaborator 以外は Issue・PR・コメント・リアクションを作れない。最長 6 か月で切れるので、
# 期限が近づいたら `--apply` をもう一度実行する（期限を延ばす API はなく、かけ直すと 6 か月後になる）
INTERACTION_LIMIT = {"limit": "collaborators_only", "expiry": "six_months"}


# CodeQL の指摘でマージを止める（ガイドブック 2.3.6、ADR-0018）。Free プランの private では使えないので public だけ
CODE_SCANNING = {
    "type": "code_scanning",
    "parameters": {
        "code_scanning_tools": [
            {
                "tool": "CodeQL",
                "security_alerts_threshold": "high_or_higher",
                "alerts_threshold": "errors",
            }
        ]
    },
}


def ruleset(public: bool = True) -> dict[str, Any]:
    rules: list[dict[str, Any]] = [
        {"type": "deletion"},
        {"type": "non_fast_forward"},
        {
            "type": "pull_request",
            "parameters": {
                # 1 人で運用しても詰まらないよう承認数は 0。人の判断はマージの操作そのもので行う
                "required_approving_review_count": 0,
                "dismiss_stale_reviews_on_push": True,
                "require_code_owner_review": False,
                "require_last_push_approval": False,
                "required_review_thread_resolution": True,
                "allowed_merge_methods": ["squash"],
            },
        },
        {
            "type": "required_status_checks",
            "parameters": {
                "strict_required_status_checks_policy": False,
                "required_status_checks": [{"context": c} for c in REQUIRED_CHECKS],
            },
        },
    ]
    if public:
        rules.append(CODE_SCANNING)
    return {
        "name": RULESET_NAME,
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "bypass_actors": [],
        "rules": rules,
    }


class GhError(Exception):
    pass


def gh(*args: str, body: dict[str, Any] | None = None) -> object:
    try:
        return gh_raw(*args, body=body)
    except GhError as e:
        raise SystemExit(str(e)) from None


def gh_raw(*args: str, body: dict[str, Any] | None = None) -> object:
    exe = shutil.which("gh")
    if exe is None:
        raise SystemExit("gh が見つからない（`mise install`）")
    cmd = [exe, "api", *args]
    if body is not None:
        cmd += ["--input", "-"]
    proc = subprocess.run(
        cmd,
        input=json.dumps(body) if body is not None else None,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0:
        raise GhError(
            f"gh api {' '.join(args)} が失敗: {proc.stderr.strip() or proc.stdout.strip()}"
        )
    return json.loads(proc.stdout) if proc.stdout.strip() else None


def current_repo() -> str:
    exe = shutil.which("gh")
    if exe is None:
        raise SystemExit("gh が見つからない（`mise install`）")
    out = subprocess.run(
        [exe, "repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    ).stdout.strip()
    if not out:
        raise SystemExit("リポジトリを特定できない。--repo <owner>/<name> を渡す")
    return out


def plan(repo: str, public: bool = True) -> list[str]:
    lines = [f"対象: {repo}", "リポジトリ設定（PATCH）:"]
    lines += [f"  {k} = {json.dumps(v, ensure_ascii=False)}" for k, v in REPO_SETTINGS.items()]
    lines.append("有効にする機能（PUT）:")
    lines += [f"  {name}（{path}）" for path, name in ENABLE_ENDPOINTS.items()]
    lines.append(
        "Actions: GITHUB_TOKEN の既定は読み取りだけ、Actions に PR を承認させない（actions/permissions/workflow）"
    )
    if public:
        lines.append(
            "Public なので（ADR-0017）: collaborator 以外の PR のワークフローは毎回承認が要る"
            "（actions/permissions/fork-pr-contributor-approval）"
        )
        lines.append(
            "Public なので（ADR-0017）: collaborator 以外は Issue・PR・コメントを作れない（interaction-limits、6 か月で切れる）"
        )
    lines.append(
        f"ルールセット `{RULESET_NAME}`（既定ブランチ）: 削除と force push を禁止、PR 必須（squash のみ）"
    )
    lines += [f"  必須チェック: {c}" for c in REQUIRED_CHECKS]
    if public:
        lines.append("  CodeQL の high 以上の指摘でマージを止める（code_scanning、ADR-0018）")
    # >>> stack:cdk
    lines.append(f"environment `{DEPLOY_ENVIRONMENT}`: main ブランチからのデプロイだけを許す")
    # <<< stack:cdk
    lines.append("ラベル（なければ作り、あれば色と説明をそろえる）:")
    lines += [f"  {name}: {desc}" for name, (_, desc) in LABELS.items()]
    return lines


def is_public(repo: str) -> bool:
    return not cast("dict[str, Any]", gh(f"repos/{repo}")).get("private", True)


def outsiders(repo: str, owner: str) -> list[str]:
    """持ち主のほかに書き込める人と鍵（collaborator・招待中・deploy key）。消すのは人が画面で行う。"""
    found: list[str] = []
    people = cast(
        "list[dict[str, Any]]",
        gh(f"repos/{repo}/collaborators?affiliation=direct&per_page=100") or [],
    )
    found += [
        f"collaborator: {p.get('login')}（{p.get('role_name')}）"
        for p in people
        if str(p.get("login", "")).lower() != owner.lower()
    ]
    invites = cast("list[dict[str, Any]]", gh(f"repos/{repo}/invitations?per_page=100") or [])
    found += [
        f"招待中: {cast('dict[str, Any]', i.get('invitee') or {}).get('login')}" for i in invites
    ]
    keys = cast("list[dict[str, Any]]", gh(f"repos/{repo}/keys?per_page=100") or [])
    found += [
        f"deploy key: {k.get('title')}（{'書き込み可' if not k.get('read_only') else '読み取り'}）"
        for k in keys
    ]
    return found


def apply_public_limits(repo: str) -> None:
    gh(
        "-X",
        "PUT",
        f"repos/{repo}/actions/permissions/fork-pr-contributor-approval",
        body=FORK_PR_APPROVAL,
    )
    try:
        limit = cast(
            "dict[str, Any]",
            gh_raw("-X", "PUT", f"repos/{repo}/interaction-limits", body=INTERACTION_LIMIT) or {},
        )
        print(f"interaction limits: {limit.get('limit')}（期限 {limit.get('expires_at')}）")
    except GhError as e:
        # 持ち主（ユーザーか組織）の単位で既に制限があると 409 になり、リポジトリでは変えられない
        print(f"interaction limits を設定できなかった（持ち主の単位の制限があるときは 409）: {e}")


def apply(repo: str, public: bool = True) -> None:
    gh("-X", "PATCH", f"repos/{repo}", body=REPO_SETTINGS)
    for path in ENABLE_ENDPOINTS:
        gh("-X", "PUT", f"repos/{repo}/{path}")
    gh("-X", "PUT", f"repos/{repo}/actions/permissions/workflow", body=WORKFLOW_PERMISSIONS)
    if public:
        apply_public_limits(repo)
    existing = cast("list[dict[str, Any]]", gh(f"repos/{repo}/rulesets") or [])
    same = [r for r in existing if r.get("name") == RULESET_NAME]
    if same:
        gh("-X", "PUT", f"repos/{repo}/rulesets/{same[0]['id']}", body=ruleset(public))
    else:
        gh("-X", "POST", f"repos/{repo}/rulesets", body=ruleset(public))
    # >>> stack:cdk
    env_path = f"repos/{repo}/environments/{DEPLOY_ENVIRONMENT}"
    policy = {"protected_branches": False, "custom_branch_policies": True}
    gh("-X", "PUT", env_path, body={"deployment_branch_policy": policy})
    branches = cast("dict[str, Any]", gh(f"{env_path}/deployment-branch-policies") or {}).get(
        "branch_policies", []
    )
    if not any(b.get("name") == "main" for b in cast("list[dict[str, Any]]", branches)):
        gh(
            "-X",
            "POST",
            f"{env_path}/deployment-branch-policies",
            body={"name": "main", "type": "branch"},
        )
    # <<< stack:cdk
    labels = cast("list[dict[str, Any]]", gh(f"repos/{repo}/labels?per_page=100") or [])
    names = {str(label.get("name")) for label in labels}
    for name, (color, desc) in LABELS.items():
        body = {"color": color, "description": desc}
        if name in names:
            gh("-X", "PATCH", f"repos/{repo}/labels/{name}", body=body)
        else:
            gh("-X", "POST", f"repos/{repo}/labels", body={"name": name, **body})


def main(argv: Sequence[str] | None = None) -> int:
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="GitHub リポジトリの設定をそろえる")
    parser.add_argument("--apply", action="store_true", help="表示した内容を適用する")
    parser.add_argument("--repo", help="<owner>/<name>（省略時はこのリポジトリ）")
    opts = parser.parse_args(argv)
    repo = opts.repo or current_repo()
    public = is_public(repo)
    print("\n".join(plan(repo, public)))
    found = outsiders(repo, repo.split("/", 1)[0])
    if found:
        print(
            "\n持ち主のほかに書き込めるもの（不要なら Settings → Collaborators / Deploy keys で外す）:"
        )
        print("\n".join(f"  {f}" for f in found))
    else:
        print("\n持ち主のほかに書き込める人・鍵はない")
    print(
        f"\n手作業: https://github.com/{repo}/settings/security_analysis で Dependency graph を有効にする（dependency-review に必要）"
    )
    if not opts.apply:
        print("\n適用するには: mise run github:settings -- --apply")
        return 0
    apply(repo, public)
    print("\n適用しました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
