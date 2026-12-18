# 仕様: P6 後半 CDK と CloudFormation を外す、getting-started、Template 設定（#14）

状態: 承認待ち <!-- 人が承認したら「承認済み（YYYY-MM-DD, @名前）」に書き換える。承認前に plan と実装へ進まない -->

## 背景

Issue #14 の「要件の整理（2026-12-19, P6 後半）」節を参照。前半の spec は `docs/specs/0014-template-init/`。

## スコープ

- スタック `cdk` に印を付ける。スタック `cfn` を作り、`infra/cfn/` に最小のテンプレートを置く
- 印を広げる
  - 複数のスタックに属する印: `>>> stack:cdk,cfn` は、列べたスタックをすべて外したときだけ消える
  - ファイルとディレクトリ: リポジトリ直下の `stacks.toml` に、スタックごとに消すパスを書く
  - テンプレート専用の印: `template` は init が必ず消す（外すスタックとしては選べない）
- init が `cdk` を外したときは、`pnpm-lock.yaml` も作り直す
- Template repository の設定を `github:settings` に足す（`template` の印の中）
- CI: 外し方 4 通り（`databricks` / `cdk` / `cfn` / 3 つすべて）で check を回すジョブ（`template` の印の中）
- `docs/getting-started.md`（Use this template から `check` が緑になるまで）

## スコープ外

- CloudFormation のデプロイ経路（別 Issue）、SAM CLI
- AWS 自体を外すこと（AWS CLI とプロファイル設定は残す）

## 受け入れ条件

1. **Given** テンプレートの複製 **When** `init --remove cdk --yes` を実行する
   **Then** `infra/cdk/`、`cdk-diff.yml`、`deploy.yml` が消え、check から tsc・vitest・cdk-synth が消え、cfn-lint は `infra/cfn/` だけを検査する。
   `pnpm-lock.yaml` に `infra/cdk` がなく、`mise run check` が通る
2. **Given** 同 **When** `init --remove cfn --yes` **Then** `infra/cfn/` が消え、cfn-lint は CDK の出力だけを検査し、`mise run check` が通る
3. **Given** 同 **When** `init --remove cdk,cfn --yes` **Then** cfn-lint の手順と `.cfnlintrc.yaml` も消え、AWS CLI と `AWS_PROFILE` は残り、`mise run check` が通る
4. **Given** テンプレート **When** `mise run check` **Then** `infra/cfn/` のテンプレートに cfn-lint がかかり、通る
5. **Given** 開始の印 `stack:cdk,cfn` と終了の印 `stack:cdk,cfn` の組 **When** `cdk` だけを外す **Then** その間は残る。両方を外すと消える
6. **Given** `stacks.toml` にないパス、またはリポジトリの外を指すパス **When** init **Then** 何も書かずに失敗する
7. **Given** 外すスタックを何も選ばない init **When** 実行する **Then** `template` の印の間は消える（Template repository の設定、外し方の CI ジョブ、その必須チェック）
8. **Given** テンプレート **When** `github:settings` を表示する **Then** `is_template: true` が含まれる。init のあとの表示には含まれない
9. **Given** PR **When** CI が走る **Then** 外し方 4 通りそれぞれで install → setup → doctor → check が ubuntu で走り、必須チェックになっている
10. **Given** `docs/getting-started.md` **When** 本人が Windows と Mac で手順どおりに進める **Then** それぞれ 10 分以内に `mise run check` が緑になる（手で確かめ、結果を tasks.md に書く）
11. **Given** この変更 **When** init をしない状態で `mise run check` **Then** 通る
