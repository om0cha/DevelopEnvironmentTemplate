# 調査: Public リポジトリを変更できる人を持ち主と AI に絞る（#22）

## 関係するコード・データ

| 場所 | 何をしているか | 今回の関わり |
| --- | --- | --- |
| `scripts/github_settings.py` | リポジトリ設定・ルールセット・ラベルを人の gh で適用する | Actions の権限、fork の PR の承認、interaction limits、書き込める人の一覧を足す |
| `.github/workflows/claude.yml` | `@claude` で Claude Code を動かす（secret と書き込み権限つき） | 呼べる人から COLLABORATOR を外す |
| ルールセット `main` | main への直 push・force push・削除を禁止、PR 必須 | 変えない（bypass なし。持ち主も PR を通す） |
| `codex-review.yml` / `cdk-diff.yml` | `pull_request` で動く。同じリポジトリのブランチからの PR だけ secret / OIDC を使う | 変えない（fork の PR には既に渡していない） |

## 分かっていること（2026-12-20 に確認）

- Public でも、push・マージ・設定の変更ができるのは書き込み権限のある人（持ち主と collaborator）だけ。外の人ができるのは fork、Issue・PR・コメントの作成まで
- `pull_request_target` を使う workflow はない。fork の PR の `pull_request` では GITHUB_TOKEN は読み取りだけで、secret も OIDC のトークンも出ない
- 外の人の PR のワークフローは、GitHub の既定では「GitHub に来て間もない初めての人」だけ承認待ちになる。全員を承認待ちにするのは `actions/permissions/fork-pr-contributor-approval` の `all_external_contributors`
- interaction limits（`collaborators_only`）は、書き込み権限のない人のコメント・Issue・PR・リアクション・編集を止める。期限は最長 6 か月で、恒久にはできない。持ち主の単位で既に制限があると 409
- ルールセットは GitHub Free では Public のリポジトリでだけ効く（Private にするとルールセットが止まる）
- cloud セッションの API ではリポジトリ設定の読み書きが拒否されるため、現在の値（collaborator の有無など）はこのセッションから見られない

## 未解決の疑問

- [ ] interaction limits が Dependabot の PR と `claude[bot]` のコメントを止めるか（ドキュメントに記述なし。推測では止めない。適用後の Dependabot の PR で確かめる）
