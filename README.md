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

1. mise を入れ、シェルで有効にする

   | OS | インストール | 有効化 |
   | --- | --- | --- |
   | macOS | `brew install mise` | `~/.zshrc` に `eval "$(mise activate zsh)"` |
   | Windows | `winget install jdx.mise` | PowerShell の `$PROFILE` に `mise activate pwsh \| Out-String \| Invoke-Expression` |

   Windows では Git for Windows を入れ、`git config --global core.longpaths true` を設定してください。

2. リポジトリで次を実行する

   ```sh
   mise trust        # このリポジトリの mise.toml を信頼する
   mise install      # Python / Node / uv / pnpm / AWS CLI / Databricks CLI / gh
   mise run setup    # Python と Node の依存を入れる
   mise run doctor   # 版と状態を検査する。問題があれば直し方を表示する
   mise run test     # テスト（Python, CDK の型検査と synth）
   ```

主なタスクは `mise tasks` で一覧できます。

| タスク | 内容 |
| --- | --- |
| `mise run setup` | 依存関係を入れる（clone 直後と lockfile 更新後） |
| `mise run doctor` | ツールの版と setup の状態を検査する |
| `mise run test` | すべてのテスト |
| `mise run cdk -- <args>` | CDK CLI（例: `mise run cdk -- diff`） |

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
├── infra/cfn/           # 素の CloudFormation テンプレート                    … P3
└── databricks/          # Declarative Automation Bundles                      … P5
```

## ロードマップ

| フェーズ | 内容 | 状態 |
| --- | --- | --- |
| P0 | 骨格と規約（本 README, git / editor 設定, docs 構造, ADR） | 完了 |
| P1 | ツールチェーン（mise, uv, pnpm, `mise run setup` / `doctor`） | 進行中 |
| P2 | 環境変数と秘密情報（mise `[env]`, `.env`, AWS / Databricks プロファイル） | 未着手 |
| P3 | 品質ゲート（`mise run check:fast` / `check`, prek, gitleaks） | 未着手 |
| P4 | エージェント層（AGENTS.md, skills と eval, hooks, MCP 切替） | 未着手 |
| P5 | ワークフローと CI/CD（research → spec → TDD → PR → retro） | 未着手 |
| P6 | テンプレート化と配布（Template repository, Copier） | 未着手 |
| P7 | 自律実行サンドボックス（Dev Container） | 未着手 |

## ライセンス

[MIT](LICENSE)
