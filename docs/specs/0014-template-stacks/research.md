# 調査: P6 後半 CDK と CloudFormation を外す、getting-started、Template 設定（#14）

前半（`docs/specs/0014-template-init/`）で、`mise run init` と、ファイルの中の印（`>>> stack:` 〜 `<<< stack:`）の仕組みを作った。
後半はこれを CDK と CloudFormation に広げる。

## 関係するコード・データ

| 場所 | 何をしているか | cdk を外すと | cfn を外すと |
| --- | --- | --- | --- |
| `infra/cdk/` | CDK アプリ（`BaseStack`、`GitHubOidcStack`）とテスト | ディレクトリごと消す | 変えない |
| `infra/cfn/` | まだない | — | ディレクトリごと消す |
| `.github/workflows/cdk-diff.yml`, `deploy.yml` | PR の `cdk diff` コメント、main からの手動デプロイ | ファイルごと消す | 変えない |
| `scripts/check.py` | tsc・vitest・cdk-synth・cfn-lint の手順 | tsc・vitest・cdk-synth を消す | 変えない |
| 同上 cfn-lint | `.cfnlintrc.yaml` の templates を検査する | cfn が残れば残す | cdk が残れば残す |
| `.cfnlintrc.yaml` | templates に `cdk.out/*.template.json` | その行を消す | `infra/cfn/**` の行を消す |
| `pnpm-workspace.yaml`, `pnpm-lock.yaml` | workspace に `infra/cdk` | packages を消し、lockfile を作り直す | 変えない |
| `.github/dependabot.yml` | npm の directories に `/infra/cdk` | その要素を消す | 変えない |
| `mise.toml` | `test:cdk` と `cdk` タスク、`test` が `test:cdk` に依存、`CDK_DISABLE_CLI_TELEMETRY` | 消す | 変えない |
| `.agents/policy.toml` | `cdk deploy/destroy` の禁止 4 件と、Claude 用の拒否 2 件 | 消す | `aws cloudformation deploy` の禁止は AWS の規則なので残す |
| `scripts/github_settings.py` | ruleset、environment `dev`（deploy.yml が使う） | environment `dev` を消す | 変えない |
| `AGENTS.md`, `README.md`, `SECURITY.md`, `tdd` スキル | CDK の置き場所・テスト・cdk-nag の説明 | 行単位で消せるものは消す | `infra/cfn/` の説明を消す |
| `.gitignore`, `biome.json`, `.markdownlint-cli2.jsonc` | `cdk.out` を除外 | 消す（残っても害はない） | 変えない |

## 事実

- 前半の印は 1 つのスタックにしか属せない。cfn-lint の手順は「cdk と cfn の両方を外したときだけ」消すべきで、今の印では表せない
- ディレクトリやファイルごと消すもの（`infra/cdk/`、ワークフロー）は、ファイルの中に印を置けない
- `pnpm-workspace.yaml` から `infra/cdk` を外すと、`pnpm-lock.yaml` の importers と合わなくなる。CI の `pnpm install` は lockfile が古いと失敗する（推測: 既定で frozen-lockfile）。init で lockfile を作り直す
- cfn-lint は SAM の Transform（`AWS::Serverless-2016-10-31`）を展開して検査する（cfn-lint は aws-sam-translator に依存している）
- GitHub の「Template repository」は REST の `PATCH /repos/{owner}/{repo}` の `is_template` で設定できる。派生リポジトリで同じ設定が入ると、派生リポジトリもテンプレートになる
- 前半の CI ジョブ（Databricks を外して check）もテンプレートのためのもの。派生リポジトリでは要らない

## 制約

- 外したあとも `mise run check` が通ること。検査を弱めない（外したスタックの検査が消えるのは、検査する対象がなくなるため）
- `scripts/` は標準ライブラリだけ

## 未解決の疑問

- [ ] `infra/cfn/` のサンプルを素の CloudFormation にするか SAM にするか（案: 素の CloudFormation の S3 バケット 1 つ。SAM の書き方は README に 1 行）
