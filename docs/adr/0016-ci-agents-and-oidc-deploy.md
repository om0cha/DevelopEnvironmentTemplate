---
status: accepted
date: 2026-12-18
deciders: [om0cha]
---

# 0016. CI のエージェントは呼ばれたときだけ動き、AWS へは OIDC のロールでだけ入る

## 背景と課題

PR や Issue から Claude Code を呼べると、手元を開かずに小さな修正やレビューを頼めます。
一方で、CI は secret を持って動くので、誰が呼べるか、何ができるかを絞る必要があります。
AWS へのデプロイは「エージェントは実行しない。CI か人が行う」（AGENTS.md）と決めていますが、CI の経路がまだありません。

## 判断の軸

- 長期のアクセスキーをどこにも置かない（ADR-0010）
- CI のエージェントは書き込み権限のある人に呼ばれたときだけ動く。手元と同じ permissions と hooks が効く
- CI のロールも自分では何も変更できず、CloudFormation（cdk bootstrap の実行ロール）を通してだけ変更する
- secret や variable が入っていないリポジトリでは、何も失敗させない（任意の機能は skip する）

## 検討した選択肢

1. `claude.yml`（@claude で呼ぶ）＋任意の `codex-review.yml`。AWS は OIDC の 2 ロール（deploy / diff）を CDK で定義する
2. PR ごとに必ずエージェントのレビューを回す
3. AWS のアクセスキーを secret に入れる

## 決定

選択肢 1 を採用する。

| 対象 | 仕組み |
| --- | --- |
| Claude | `.github/workflows/claude.yml`（claude-code-action）。`@claude` を含むコメント・レビュー・Issue で動く。OWNER / MEMBER だけ（ADR-0017 で COLLABORATOR を外した）。secret `CLAUDE_CODE_OAUTH_TOKEN` か `ANTHROPIC_API_KEY` |
| Codex | `.github/workflows/codex-review.yml`（openai/codex-action）。variable `CODEX_REVIEW=true` のときだけ PR を開いたときにレビューする。Codex は作業ツリーの読み取りだけ、コメントは別のジョブが書く |
| AWS のロール | `infra/cdk/lib/github-oidc-stack.ts`。GitHub の OIDC プロバイダーと 2 つのロール。deploy は environment `dev` のジョブだけ、diff は PR のジョブだけが使える。どちらも cdk bootstrap のロールを引き受けるだけ（diff は lookup ロールのみ） |
| デプロイ | `.github/workflows/deploy.yml`。main からの手動実行だけ。environment `dev` で承認者を足せる。`mise run check` を通してから `cdk deploy`。`GitHubOidcStack` は CI からはデプロイしない |
| 差分の確認 | `.github/workflows/cdk-diff.yml`。CDK を変える PR に `cdk diff` をコメントする（前回のコメントは書き換える） |
| プロファイル | `mise.toml` の `AWS_PROFILE` は GitHub Actions では空になる（OIDC の環境変数の認証情報を使うため） |

`GitHubOidcStack` は人が手元で一度だけ `mise run cdk -- deploy GitHubOidcStack` する（エージェントには拒否される）。
`issue_comment` は zizmor が危険な起動条件として扱うが、呼べる人を限っているので理由を書いて抑止する。

### 結果

- 良い点: アクセスキーなしでデプロイと差分の確認ができる。CI のロールが漏れても、引き受けられるのは bootstrap のロールだけ
- 悪い点: 最初に人の作業が要る（OIDC スタックのデプロイ、variable と secret の登録）。
  Claude / Codex の CI 実行は API の利用料がかかる。cdk bootstrap の実行ロールは既定で AdministratorAccess なので、
  本番では `cdk bootstrap --cloudformation-execution-policies` で絞る
- 見直す条件: 本番アカウントを足すとき（environment `prod` と承認者、実行ロールの権限を決める）

## 参考（2026-12-18 確認）

- [claude-code-action](https://github.com/anthropics/claude-code-action)、[openai/codex-action](https://github.com/openai/codex-action)
- [GitHub Actions の OIDC で AWS に入る](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)
- [CDK bootstrap のロール](https://docs.aws.amazon.com/cdk/v2/guide/bootstrapping-env.html)
