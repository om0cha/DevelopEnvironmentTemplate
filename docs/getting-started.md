# はじめかた（新しいリポジトリを作る）

このテンプレートから新しいリポジトリを作り、`mise run check` が緑になるまでの手順です。目安は 10 分です。
一度だけ行う準備（mise と Git の導入）は、すでにあれば飛ばしてください。

## 0. 一度だけの準備

| OS | mise を入れる | シェルで有効にする |
| --- | --- | --- |
| macOS | `brew install mise` | `~/.zshrc` に `eval "$(mise activate zsh)"` |
| Windows | `winget install jdx.mise` | PowerShell の `$PROFILE` に `mise activate pwsh \| Out-String \| Invoke-Expression` |

Windows では Git for Windows を入れ、`git config --global core.longpaths true` を設定します。
GitHub CLI（`gh`）は手順 2 で mise が入れます。

## 1. テンプレートからリポジトリを作る

GitHub でこのリポジトリを開き、「Use this template」→「Create a new repository」で作ります。
作ったリポジトリを clone して、その中に移ります。

```sh
git clone https://github.com/<あなた>/<新しいリポジトリ>.git
cd <新しいリポジトリ>
```

## 2. 自分のプロジェクト用にする

```sh
mise trust          # このリポジトリの mise.toml を信頼する
mise install        # ツールを入れる（初回は数分かかる）
mise run init       # プロジェクト名と、外すスタックを聞かれる
```

`mise run init` で聞かれるのは 2 つです。

| 質問 | 答え方 |
| --- | --- |
| プロジェクト名 | 英小文字とハイフン（例: `sales-etl`）。README の見出しと `pyproject.toml` / `package.json` の名前になる。Python のコードは `src/app/` のまま |
| 外すスタック | 使わないものをカンマ区切りで（例: `databricks,cfn`）。全部使うなら Enter |

外せるスタックは次の 3 つです。どれを外しても `mise run check` は通ります。

| スタック | 外すと消えるもの |
| --- | --- |
| `cdk` | CDK のアプリ（`infra/cdk/`）、PR の `cdk diff` とデプロイのワークフロー、tsc・vitest・cdk-synth の検査 |
| `cfn` | 素の CloudFormation / SAM のテンプレート置き場（`infra/cfn/`） |
| `databricks` | Databricks CLI、プロファイルの設定と doctor の検査 |

AWS CLI と AWS のプロファイルの設定は、どれを外しても残ります。
結果が気に入らなければ `git checkout .` と `git clean -fd` で元に戻し、もう一度 `mise run init` を実行します。

## 3. 依存を入れて検査する

```sh
mise install        # init で外したツールを除いて、入れ直す
mise run setup      # Python と Node の依存、git hook
mise run doctor     # 版と状態を検査する（AWS などのプロファイルがない警告は、手順 5 のあとで消える）
mise run check      # すべての検査。緑になれば完了
```

緑になったら、init の結果をコミットして push します。

```sh
git add -A
git commit -m "chore: initialize from template"
git push
```

## 4. GitHub の設定をそろえる

```sh
mise run github:settings              # 何を変えるかを表示する
mise run github:settings -- --apply   # 自分の gh の認証で適用する（管理者権限が要る）
```

表示の最後に出る手作業（Dependency graph を有効にする）も行います。

Public のリポジトリでは、外の人の Issue・PR・コメントを止める設定（interaction limits）も入ります。
これは最長 6 か月で切れるので、表示された期限が近づいたら `-- --apply` をもう一度実行します。
持ち主のほかに書き込める人や deploy key が表示されたら、不要なものを Settings で外します（ADR-0017）。

## 5. 認証を設定する（使うものだけ）

```sh
cp mise.local.toml.example mise.local.toml   # 個人のプロファイル名など（Windows は Copy-Item）
aws configure sso --profile devenv-dev       # AWS（IAM Identity Center）
databricks auth login --host <ワークスペースURL> --profile devenv-dev   # Databricks を外していなければ
```

プロファイル名を変えたときは、`mise.local.toml` の `AWS_PROFILE` などを合わせます。
CDK でデプロイする場合の準備（bootstrap と OIDC のロール）は、README の「PR から呼ぶエージェントとデプロイ」にあります。

## 6. 会話の記録を残す（任意）

Claude Code は会話の記録（指示、読んだファイル、実行したコマンドと出力）を手元の `~/.claude/projects/` に保存し、
既定では古いものを消します。後から調べたり、知識として振り返ったりしたいなら、**個人の** `~/.claude/settings.json` で
`cleanupPeriodDays`（残す日数）を長くします。この設定は PC 上のすべてのプロジェクトに効くので、テンプレートには入れていません（ADR-0018）。
記録には読んだ社内データも平文で残るので、会社の規程にある保存期間に合わせてください。

## うまくいかないとき

- まず `mise run doctor` を実行します。問題の箇所と直し方が表示されます
- `mise run check` の全出力は `.logs/check/<検査名>.log` にあります
