"""GitHub リポジトリの設定（セキュリティ機能・マージ方法・main のルールセット・ラベル）をそろえる（ADR-0013）。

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


def ruleset() -> dict[str, Any]:
    return {
        "name": RULESET_NAME,
        "target": "branch",
        "enforcement": "active",
        "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
        "bypass_actors": [],
        "rules": [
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
        ],
    }


def gh(*args: str, body: dict[str, Any] | None = None) -> object:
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
        raise SystemExit(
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


def plan(repo: str) -> list[str]:
    lines = [f"対象: {repo}", "リポジトリ設定（PATCH）:"]
    lines += [f"  {k} = {json.dumps(v, ensure_ascii=False)}" for k, v in REPO_SETTINGS.items()]
    lines.append("有効にする機能（PUT）:")
    lines += [f"  {name}（{path}）" for path, name in ENABLE_ENDPOINTS.items()]
    lines.append(
        f"ルールセット `{RULESET_NAME}`（既定ブランチ）: 削除と force push を禁止、PR 必須（squash のみ）"
    )
    lines += [f"  必須チェック: {c}" for c in REQUIRED_CHECKS]
    # >>> stack:cdk
    lines.append(f"environment `{DEPLOY_ENVIRONMENT}`: main ブランチからのデプロイだけを許す")
    # <<< stack:cdk
    lines.append("ラベル（なければ作り、あれば色と説明をそろえる）:")
    lines += [f"  {name}: {desc}" for name, (_, desc) in LABELS.items()]
    return lines


def apply(repo: str) -> None:
    gh("-X", "PATCH", f"repos/{repo}", body=REPO_SETTINGS)
    for path in ENABLE_ENDPOINTS:
        gh("-X", "PUT", f"repos/{repo}/{path}")
    existing = cast("list[dict[str, Any]]", gh(f"repos/{repo}/rulesets") or [])
    same = [r for r in existing if r.get("name") == RULESET_NAME]
    if same:
        gh("-X", "PUT", f"repos/{repo}/rulesets/{same[0]['id']}", body=ruleset())
    else:
        gh("-X", "POST", f"repos/{repo}/rulesets", body=ruleset())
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
    print("\n".join(plan(repo)))
    print(
        f"\n手作業: https://github.com/{repo}/settings/security_analysis で Dependency graph を有効にする（dependency-review に必要）"
    )
    if not opts.apply:
        print("\n適用するには: mise run github:settings -- --apply")
        return 0
    apply(repo)
    print("\n適用しました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
