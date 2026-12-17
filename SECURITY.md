# セキュリティポリシー

## 脆弱性の報告

脆弱性を見つけたら、公開の Issue ではなく GitHub の
[Private vulnerability reporting](../../security/advisories/new)（Security タブ → Report a vulnerability）から報告してください。
受け取ったら 5 営業日以内に返信します。

## このリポジトリの対策

| 対策 | 仕組み |
| --- | --- |
| 秘密情報をコミットしない | `.gitignore`、コミット前の gitleaks（prek）、`mise run check` での履歴の検査、GitHub の push protection |
| 依存の脆弱性 | Dependabot alerts / security updates、PR ごとの dependency-review、Renovate による定期更新（公開から 1 日以上の版だけ） |
| コードの脆弱性 | CodeQL（Python, TypeScript, GitHub Actions） |
| CI の改ざん | Actions は commit SHA で固定し、workflow の権限は最小（`contents: read`）。zizmor で検査 |
| AWS の設定 | cdk-nag（AwsSolutions）と cfn-lint。長期のアクセスキーは使わない（ADR-0010） |
| エージェント | `.env` の読み取りとデプロイ系コマンドを permissions と hook で拒否（ADR-0012） |

詳細と判断の理由は [ADR-0013](docs/adr/0013-ci-and-supply-chain-security.md) にあります。
