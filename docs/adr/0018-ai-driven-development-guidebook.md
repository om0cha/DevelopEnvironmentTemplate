---
status: accepted
date: 2026-12-22
deciders: [om0cha]
---

# 0018. デジタル庁の AI 駆動開発実践ガイドブックに合わせ、合わない点は理由を残す

## 背景と課題

デジタル庁「AI 駆動開発実践ガイドブック」（DS-930、2026-12-17 版 1.0）が公開された。政府情報システム向けだが、
AI エージェントの設定・権限・品質ゲート・記録について具体的な設定例がある。テンプレートと照らし、
設定の追加で閉じられる差を閉じ、合わせない点は理由を残す（#28、`docs/specs/0028-guidebook-alignment/`）。

## 判断の軸

- テンプレートだけで閉じられるものを入れる。組織の判断（責任体制、調達、managed-settings の配布、ログの保存先）は入れない
- Mac と Windows ネイティブの両方で動くこと（ADR-0005）
- 1 人で回せる運用の重さに収まること

## 検討した選択肢

1. ガイドブックの設定例をそのまま入れる
2. 目的が同じ仕組みを既存の構成に入れ、合わない点は理由を残す
3. 何もしない（個人のテンプレートには過剰とみなす）

## 決定

選択肢 2 を採用する。理由: 設定例の一部（sandbox、`git push` の全面拒否）は Windows ネイティブや PR を出すエージェントの流れと両立しない。目的が同じなら仕組みはこのリポジトリのものでよい。

### ガイドブックとの対応

| ガイドブック | このリポジトリ |
| --- | --- |
| 1.7.6, 2.1.3 停止ルール（同じ方針で 2 回失敗したら止まる） | AGENTS.md「作業を止める条件」。Stop フックの 3 回は数えるものが違う（ADR-0015） |
| 2.3.2 `disableBypassPermissionsMode` | `.claude/settings.json` |
| 2.3.2 `.env`・`secrets/`・認証情報ディレクトリの読み取り拒否 | Claude の deny（Read ツール）、Codex の filesystem deny、guard-secrets フック（Bash の `cat ~/.aws/...` なども止める。`aws` コマンドがプロファイルを使うのは止めない） |
| 2.3.6 マージ前の SAST で指摘を止める | ruleset の `code_scanning`（CodeQL、high 以上）。public のときだけ |
| 1.4.3 AI 利用ログ（ツール・モデル・区分・採否・PR） | PR の「AI 利用」節（pr-check が確かめる）と commit の trailer |
| 2.3.7 AI 生成コードのレビュー項目 | `docs/review/viewpoints.md`（普遍的な観点だけ。プロジェクト固有は追記） |
| 1.6.8 ライセンス | dependency-review の拒否一覧と PR への要約 |
| 1.6.5 カバレッジ目標 | Python は全体 80%、CDK はファイルごとに行 80% |

### 意図的に合わせない点

| 設定例 | このリポジトリ | 理由 |
| --- | --- | --- |
| `Bash(git push *)` を拒否 | ブランチへの push は許す（main と force push は拒否） | エージェントがブランチに push して PR を出す流れを採っている。main は ruleset が守る |
| `Bash(curl *)`・`Bash(wget *)` を拒否 | 拒否しない | コマンドの型では他の手段（Python、PowerShell）を止めきれない。守りの本体は IAM と認証情報を見せないこと（ADR-0013） |
| sandbox を有効にし、使えなければ失敗させる | 入れない | Claude Code の sandbox は macOS・Linux・WSL2 だけで、Windows ネイティブでは動かない。P7 の Dev Container で扱う |
| `cleanupPeriodDays: 90` | テンプレートでは決めない | PC 上のすべてのプロジェクトの記録に効く個人の設定。記録を長く残したい人もいるので、`docs/getting-started.md` に説明だけ置く |
| SBOM を PR ごとに作る | 作らない | 配布物も照合の運用もまだない。作っても次のアクションにつながらない。本番のデプロイ経路ができたら照合と Issue 化までを一緒に設計する |

### ライセンスの拒否一覧

- 役割分担: 拒否一覧は「絶対に使わないライセンスを止める柵」。一覧にないライセンスと、判定できないライセンスは止まらない（action はそれを知らせるだけ）ので、`comment-summary-in-pr: always` の要約を見てレビューで確かめる
- `deny-licenses` は v4.7.2（#958）で非推奨になった。理由は [Issue 938](https://github.com/actions/dependency-review-action/issues/938) の提案で、拒否一覧は copyleft の変種や商用系を書き漏らしやすく、リスクを少ししか減らさないこと。コメントの多くは削除に反対で、v5.0.0 と v5.0.1 では削除されていない（2026-12-22 確認）
- 削除されたら（Dependabot が上げた版で設定エラーになったら）`allow-licenses`（許可一覧）に移る

### 結果

- 良い点: ガイドブックのどの章に何で応えているかを説明できる。承認なしモードと、ホームの認証情報の読み取りが止まる。CodeQL の指摘でマージが止まる
- 悪い点 / 受け入れるコスト: PR ごとに「AI 利用」節を書く手間。`code_scanning` 規則は CodeQL の結果が出るまでマージを待たせる。Read の deny は allow で穴を開けられないため、`.env.*` は代表的な名前を列挙し、残りは guard-secrets フックに任せる
- 見直す条件: ガイドブックの改訂。Windows ネイティブで sandbox が使えるようになったとき。`deny-licenses` が削除されたとき。会社で AI 利用ログの保存先が用意されたとき（Bash の実行ログを足す）

## 選択肢の比較

### 選択肢 1: 設定例をそのまま入れる

- 良い: 対応を説明しやすい
- 悪い: Windows ネイティブで sandbox が失敗する。`git push` の拒否で PR の流れが止まる

### 選択肢 2: 目的が同じ仕組みを入れ、合わない点を残す

- 良い: 既存の仕組み（policy.toml、github_settings、pr-check）に乗り、運用が増えない
- 悪い: ガイドブックとの差を ADR で追い続ける必要がある

### 選択肢 3: 何もしない

- 良い: 手間がない
- 悪い: 会社で使うときに、AI の利用と権限を説明する材料がない

## 参考

- [AI 駆動開発実践ガイドブック（DS-930）](https://www.digital.go.jp/assets/contents/node/basic_page/field_ref_resources/e2a06143-ed29-4f1d-9c31-0f06fca67afc/d6556305/20261217_resources_standard_guidelines_guideline_01.pdf)（2026-12-20 確認）
- [Claude Code の sandbox](https://code.claude.com/docs/en/sandboxing)、[settings reference](https://code.claude.com/docs/en/settings-reference)（2026-12-21 確認）
- [Codex の permissions](https://learn.chatgpt.com/docs/permissions)（2026-12-21 確認）
- [dependency-review-action](https://github.com/actions/dependency-review-action)（2026-12-22 確認）
