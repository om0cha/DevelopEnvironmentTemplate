# 仕様: P6 後半 CDK と CloudFormation を外す、getting-started、Template 設定（#14）

状態: 承認済み（2026-12-19, @om0cha）

## 背景

Issue #14 の「要件の整理（2026-12-19, P6 後半）」節を参照。前半の spec は `docs/specs/0014-template-init/`。

## 用語

| 用語 | 意味 |
| --- | --- |
| スタック | init で外せる技術の単位。今は `databricks`（前半で作った）、`cdk`、`cfn`（CloudFormation） |
| 印 | init がどこを消せばよいかを示すコメント。ファイルの中で、消してよい行の前に `>>> stack:<スタック名>`、後ろに `<<< stack:<スタック名>` を書く。コメントの記号（`#` や `<!-- -->`）は問わない |
| 外す | init がスタックの印の間の行と、そのスタックのファイルを消すこと。テンプレート本体は変えず、派生リポジトリだけが変わる |
| 派生リポジトリ | GitHub の「Use this template」でテンプレートから作ったリポジトリ |
| `stacks.toml` | 今回新しく置くファイル。ファイルの中に印を書けないもの（`infra/cdk/` のようなディレクトリや、ワークフローのファイル）を、スタックごとに列べる |

## スコープ

前半の印には 3 つの制約がある。1 つの印は 1 つのスタックにしか属せない。ファイルごとは消せない。テンプレート専用のものを区別できない。今回はこの 3 つを解き、そのうえで CDK と CloudFormation を外せるようにする。

| 項目 | 内容 |
| --- | --- |
| 複数のスタックに属する印 | `>>> stack:cdk,cfn` のように名前を列べた印は、列べたスタックをすべて外したときだけ消える。cfn-lint は CDK の出力と `infra/cfn/` の両方を検査するので、この形にする |
| ファイルごと消す | `stacks.toml` に、スタックごとに消すパスを書く。init はそのパスを消す |
| テンプレート専用の印 | スタック名 `template` の印は、init が必ず消す（外すスタックとしては選べない）。Template repository の設定と、外し方を確かめる CI ジョブに付ける |
| `cdk` のスタック | CDK 本体、`cdk-diff.yml` と `deploy.yml`、tsc・vitest・cdk-synth の検査、Dependabot の CDK 向けの設定、`cdk` の禁止規則に印を付ける。外したら init が `pnpm-lock.yaml` を作り直す |
| `cfn` のスタック | `infra/cfn/` に、素の CloudFormation で S3 バケットを 1 つ作るテンプレートを置き、cfn-lint をかける |
| Template repository | `github:settings` に「テンプレートとして公開する」設定（`is_template`）を足す。`template` の印の中に置く |
| CI | 外し方 4 通り（`databricks` / `cdk` / `cfn` / 3 つすべて）で check を回すジョブ。`template` の印の中に置く |
| getting-started | `docs/getting-started.md`。Use this template から `mise run check` が緑になるまでの手順 |

## スコープ外

- CloudFormation のデプロイ経路（別 Issue）、SAM CLI、SAM のサンプル
- AWS 自体を外すこと（AWS CLI と AWS のプロファイル設定は残す）

## 受け入れ条件

「複製」は、テンプレートを `git clone` したもの。どの条件も、1 行が 1 つのテストになる。

| # | Given（前提） | When（操作） | Then（結果） | 確かめ方 |
| --- | --- | --- | --- | --- |
| 1 | 複製 | `init --remove cdk --yes` | `infra/cdk/`、`cdk-diff.yml`、`deploy.yml` が消える。check から tsc・vitest・cdk-synth が消え、cfn-lint は `infra/cfn/` だけを検査する。`pnpm-lock.yaml` に `infra/cdk` がない。`mise run check` が通る | pytest と CI |
| 2 | 複製 | `init --remove cfn --yes` | `infra/cfn/` が消え、cfn-lint は CDK の出力だけを検査する。`mise run check` が通る | pytest と CI |
| 3 | 複製 | `init --remove cdk,cfn --yes` | cfn-lint の手順と `.cfnlintrc.yaml` も消える。AWS CLI と `AWS_PROFILE` は残る。`mise run check` が通る | pytest と CI |
| 4 | テンプレートのまま | `mise run check` | `infra/cfn/` のテンプレートに cfn-lint がかかり、通る | CI |
| 5 | `stack:cdk,cfn` の印の組があるファイル | `cdk` だけを外す / `cdk` と `cfn` を外す | 前者では印の間が残り、後者では消える | pytest |
| 6 | `stacks.toml` に、存在しないパスか、リポジトリの外を指すパスがある | init | どのファイルも書き換えずに、そのパスを示して失敗する | pytest |
| 7 | 複製 | 外すスタックを何も選ばずに init | `template` の印の間が消える（Template repository の設定、外し方の CI ジョブ、その必須チェック） | pytest |
| 8 | テンプレートのまま / init のあと | `mise run github:settings`（表示だけ） | 前者には `is_template: true` があり、後者にはない | pytest |
| 9 | PR | CI が走る | 外し方 4 通りそれぞれで install → setup → doctor → check が ubuntu で走り、どれもマージの必須チェックになっている | CI |
| 10 | `docs/getting-started.md` | 本人が Windows と Mac で手順どおりに進める | それぞれ 10 分以内に `mise run check` が緑になる | 手で確かめ、結果を tasks.md に書く |
| 11 | この変更 | init をしない状態で `mise run check` | 通る | CI |
