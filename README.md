# DevelopEnvironmentTemplate

エージェント駆動開発（Claude Code / Codex）を前提にした、Mac / Windows 共通の開発環境テンプレートです。
GitHub の「Use this template」で新しいリポジトリを作ると、ツールチェーン・品質ゲート・エージェント設定・
チケット駆動のワークフローがそろった状態から開発を始められます。

> **状態**: 構築中です。下の「ロードマップ」のフェーズ順に整備しています。

## 前提

| 項目 | 内容 |
| --- | --- |
| OS | macOS / Windows（ネイティブ。WSL2 は前提にしない） |
| ハーネス | Claude Code, Codex |
| 主なスタック | Python, AWS（CDK は TypeScript, CloudFormation）, Databricks |
| 環境管理 | mise（ツールの版・環境変数・タスクの唯一の入口） |
| パッケージ | uv（Python）, pnpm（Node / TypeScript） |
| チケット | GitHub Issues + Projects |

## はじめかた

このテンプレートから新しいリポジトリを作るときは、[docs/getting-started.md](docs/getting-started.md) の手順に従ってください（目安 10 分）。
下はこのリポジトリ自体で作業するときの手順です。

1. mise を入れ、シェルで有効にする

   | OS | インストール | 有効化 |
   | --- | --- | --- |
   | macOS | `brew install mise` | `~/.zshrc` に `eval "$(mise activate zsh)"` |
   | Windows | `winget install jdx.mise` | PowerShell の `$PROFILE` に `mise activate pwsh \| Out-String \| Invoke-Expression` |

   Windows では Git for Windows を入れ、`git config --global core.longpaths true` を設定してください。

2. リポジトリで次を実行する

   ```sh
   mise trust        # このリポジトリの mise.toml を信頼する
   mise run init     # テンプレートから作った直後に 1 回だけ。プロジェクト名と、外すスタックを聞く
   mise install      # mise.toml の [tools] のツールを入れる
   mise run setup    # Python と Node の依存を入れ、git hook を入れる
   mise run doctor   # 版と状態を検査する。問題があれば直し方を表示する
   mise run check    # すべての検査（CI と同じ）
   ```

3. 環境変数と認証を設定する（初回のみ）

   ```sh
   cp mise.local.toml.example mise.local.toml   # 個人のプロファイル名など（任意）
   cp .env.example .env                         # アプリの秘密の値（必要なときだけ）
   aws configure sso --profile devenv-dev       # AWS（IAM Identity Center）
   # >>> stack:databricks
   databricks auth login --host <ワークスペースURL> --profile devenv-dev
   # <<< stack:databricks
   ```

   Windows の PowerShell では `cp` の代わりに `Copy-Item` を使います。

主なタスクは `mise tasks` で一覧できます。

| タスク | 内容 |
| --- | --- |
| `mise run init` | テンプレートを自分のプロジェクト用にする（名前と、外すスタックを聞く。最初に 1 回） |
| `mise run setup` | 依存関係を入れる（clone 直後と lockfile 更新後） |
| `mise run doctor` | ツールの版と setup の状態を検査する |
| `mise run check` | すべての検査（lint・型・テスト・synth・cfn-lint・秘密情報）。CI と同じ |
| `mise run check:fast` | 変更ファイルに関係する軽い検査だけ（数秒）。コミット前に自動で走る |
| `mise run fmt` | 自動で直せる指摘を直す（整形・import 順など） |
| `mise run test` | テストだけ |
| `mise run agents:sync` | `.agents/skills/` を `.claude/skills/` へ複製する |
| `mise run skills:eval -- <名前>` | スキルを Claude Code / Codex で解かせ、合格率・トークン・時間を測る |
| `mise run skills:usage` | スキルの利用回数と、使われていないスキル |
| `mise run github:settings` | リポジトリ設定（セキュリティ機能・main のルールセット・変更できる人の制限）を表示。`-- --apply` で人が適用 |
| `mise run tools:audit` / `tools:outdated` | mise のツールの脆弱性（OSV.dev）/ 新しい版を確かめる |
| `mise run cdk -- <args>` | CDK CLI（例: `mise run cdk -- diff`） <!-- stack-line:cdk --> |
| `mise run secrets:scan` | git の履歴に秘密情報がないか検査する |

## 環境変数と秘密情報

値の種類ごとに置き場所を 1 つに決めています（[ADR-0010](docs/adr/0010-env-vars-and-secrets.md)）。

| 種類 | 置き場所 | git |
| --- | --- | --- |
| 秘密でない共通の既定値 | `mise.toml` の `[env]` | 管理する |
| 個人ごとの値（プロファイル名など） | `mise.local.toml` | 管理しない |
| アプリの秘密の値 | `.env` | 管理しない |
| AWS / Databricks の認証情報 | SSO / OAuth のプロファイル（ファイルには書かない） | — |

`.env` の値は `mise run` のタスク出力で `[redacted]` に置き換わります。
AWS の長期アクセスキーは使いません。`aws sso login` で短命の認証情報を取得してください。

## 品質ゲート

検査はすべて `scripts/check.py` に集約し、`mise run check` / `check:fast` から呼びます（[ADR-0011](docs/adr/0011-quality-gates.md)）。
画面には失敗した検査・失敗箇所の抜粋・直し方だけが出ます。全出力は `.logs/check/` に残ります。

| 対象 | 検査 |
| --- | --- |
| Python | ruff（lint / format）, pyright（strict）, pytest + coverage |
| JSON | biome |
| TypeScript（CDK） | biome, tsc, vitest（CDK の assertions とスナップショット） <!-- stack-line:cdk --> |
| AWS（CDK） | cdk synth（cdk-nag の AwsSolutions を含む）, cfn-lint <!-- stack-line:cdk --> |
| AWS（CloudFormation / SAM） | cfn-lint（`infra/cfn/`） <!-- stack-line:cfn --> |
| Markdown / YAML / TOML | markdownlint, yamllint, taplo |
| 秘密情報 | gitleaks（コミット前はステージ済みの変更、`check` では履歴） |

コミット前には prek（pre-commit 互換の git hook）が `check:fast` を実行します。
git hook は `mise` と `.venv` が PATH にあるシェル（`mise activate` 済み）で動きます。

## エージェント

規約の正本は [AGENTS.md](AGENTS.md) です。Claude Code は [CLAUDE.md](CLAUDE.md) から import し、Codex は直接読みます。
守らせたいことは permissions・hook・検査で強制し、スキルは評価と利用ログで棚卸しします（[ADR-0012](docs/adr/0012-agent-layer.md)）。

| 置き場所 | 内容 |
| --- | --- |
| `.agents/skills/<名前>/` | スキルの正本（`SKILL.md` と `evals/evals.json`）。`spec` / `tdd` / `retro` / `adr-new` |
| `.claude/settings.json` | permissions（秘密ファイル・デプロイ・force push の拒否。Bash の項目は policy.toml から生成）と hooks |
| `.claude/agents/reviewer.md` | PR 前のレビュー用サブエージェント |
| `.codex/config.toml` | Codex の権限プロファイルと環境変数の方針。初回に trust が必要 |
| `.agents/policy.toml` | エージェントに実行させないコマンドの正本。Claude と Codex の設定へ書き出す |
| `.mcp.json` | MCP サーバーの定義（使うかは初回に承認。[ADR-0009](docs/adr/0009-mcp-vs-cli.md)） |

## CI とセキュリティ

PR と main への push で、3 OS の `bootstrap`（setup → doctor → check）、CodeQL、dependency-review、`mise-audit` が動きます。
マージに必須なのは ubuntu と windows の `bootstrap`、CodeQL、dependency-review、`pr-check`（PR のタイトルと本文）です。macOS はランナー不足で起動しないことがあるため、結果は見えますが必須にしていません（[ADR-0013](docs/adr/0013-ci-and-supply-chain-security.md)）。

テンプレートから作ったリポジトリでは、最初に一度だけ次を行います。

1. Settings → Advanced Security で **Dependency graph** を有効にする（API では切り替えられない。無効のままだと dependency-review が 403 で落ちる）
2. `mise run github:settings -- --apply`（管理者が自分の gh で実行）
3. `.github/CODEOWNERS` を自分のアカウントかチームに書き換える

依存の更新は Dependabot が行います。脆弱性の修正はすぐに、版の更新は月 1 回まとめて PR が来ます。
Dependabot が見ない `mise.toml` のツールは、`mise audit` で脆弱性を検査し（PR と毎月 1 日）、新しい版があれば毎月 Issue で知らせます（[ADR-0014](docs/adr/0014-dependency-updates-dependabot-and-mise-audit.md)）。

脆弱性の報告方法と対策の一覧は [SECURITY.md](SECURITY.md) にあります。

## PR から呼ぶエージェントとデプロイ

どれも任意です。secret や variable を入れるまでは動かず、CI も失敗しません（[ADR-0016](docs/adr/0016-ci-agents-and-oidc-deploy.md)）。

| 使いたいこと | 入れるもの | 使い方 |
| --- | --- | --- |
| PR / Issue から Claude に頼む | secret `CLAUDE_CODE_OAUTH_TOKEN`（`claude setup-token`）か `ANTHROPIC_API_KEY` | コメントに `@claude 〇〇して` |
| PR を Codex にレビューさせる | variable `CODEX_REVIEW=true`、secret `OPENAI_API_KEY` | PR を開くと自動でコメント |
| PR に `cdk diff` を出す | 下の OIDC スタック、variable `AWS_DIFF_ROLE_ARN`、`AWS_REGION` | CDK を変える PR で自動 <!-- stack-line:cdk --> |
| AWS にデプロイする | 下の OIDC スタック、environment `dev` の variable `AWS_DEPLOY_ROLE_ARN`、`AWS_REGION` | Actions → deploy → Run workflow（main のみ） <!-- stack-line:cdk --> |

<!-- >>> stack:cdk -->
CDK で AWS にデプロイする場合は、最初に人が一度だけ次を行います（エージェントにはデプロイさせません）。

1. `infra/cdk/cdk.json` の `github:repository` を自分のリポジトリにする（アカウントに GitHub の OIDC プロバイダーが既にあれば `github:oidcProviderArn` も）
2. `mise run cdk -- bootstrap` と `mise run cdk -- deploy GitHubOidcStack`（管理者のプロファイルで）
3. 出力された 2 つのロールの ARN を、上の variable に登録する

<!-- <<< stack:cdk -->

## 設計の考え方

1. **入口は 1 つ**: 人もエージェントも CI も `mise run <task>` だけを叩く。検証は `mise run check` に集約する。
2. **ハーネス非依存**: 規約の正本は `AGENTS.md` と `.agents/skills/`。Claude Code 固有の設定は薄いアダプタに留める。
3. **プロンプトより仕組み**: 守らせたいことは git hook と CI で機械的に強制する。
4. **エージェントは最小権限**: `.env` を読ませず、本番環境には触れさせない。デプロイは CI か人が行う。
5. **リポジトリが唯一の記憶**: 仕様・計画・判断理由は `docs/` に置く。詳細は [docs/README.md](docs/README.md)。

判断の経緯は [docs/adr/](docs/adr/README.md) にあります。

## ディレクトリ構成

各ディレクトリは、それを使うフェーズで追加します（[ADR-0002](docs/adr/0002-repository-layout.md)）。

```text
.
├── AGENTS.md            # エージェント向けの地図（約 100 行）                 … P4
├── CLAUDE.md            # AGENTS.md を import し Claude 固有の差分だけ書く    … P4
├── mise.toml            # ツールの版・環境変数・タスク                         … P1
├── pyproject.toml       # Python プロジェクト（uv）                           … P1
├── .agents/skills/      # スキルの正本（Claude 側へは同期）                    … P4
├── .claude/ .codex/     # ハーネス別の設定                                    … P4
├── .github/             # CI（bootstrap は P1）、Issue / PR テンプレート      … P5
├── docs/                # 仕様・実行計画・ADR・参考資料                       … P0
├── src/                 # Python パッケージ                                   … P1
├── tests/               # Python テスト                                       … P1
├── infra/cdk/           # AWS CDK アプリ（TypeScript）                        … P1
├── scripts/             # 補助スクリプト（Python, 標準ライブラリのみ）         … P1
└── infra/cfn/           # 素の CloudFormation / SAM テンプレート              … P6
```

## ロードマップ

| フェーズ | 内容 | 状態 |
| --- | --- | --- |
| P0 | 骨格と規約（本 README, git / editor 設定, docs 構造, ADR） | 完了 |
| P1 | ツールチェーン（mise, uv, pnpm, `mise run setup` / `doctor`） | 完了 |
| P2 | 環境変数と秘密情報（mise `[env]`, `.env`, AWS / Databricks プロファイル） | 完了 |
| P3 | 品質ゲート（`mise run check:fast` / `check`, prek, gitleaks） | 完了 |
| P4 | エージェント層（AGENTS.md, skills と eval, hooks, MCP 切替） | 完了（実走確認は手元で） |
| P5 | ワークフローと CI/CD（P5-1: CI とセキュリティ / P5-2: 開発フロー） | 完了 |
| P6 | テンプレート化と配布（Template repository, `mise run init` でスタックを選ぶ） | 完了 |
| P7 | 自律実行サンドボックス（Dev Container） | 未着手 |

## ライセンス

[MIT](LICENSE)
