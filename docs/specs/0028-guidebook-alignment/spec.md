# 仕様: ガイドブック準拠（#28）

状態: 承認済み（2026-12-22, @om0cha）

## 背景

Issue #28 を参照。デジタル庁「AI 駆動開発実践ガイドブック」に照らした評価のうち、設定の追加で閉じられるもの（実行計画の P6+）を入れる。

## 用語

| 用語 | 意味 |
| --- | --- |
| ガイドブック | デジタル庁「AI 駆動開発実践ガイドブック」（DS-930、2026-12-17 版 1.0）。章番号はこの文書のもの |
| 停止条件 | エージェントが作業を止めて人に判断を仰ぐ条件。AGENTS.md に書く |
| bypassPermissions | Claude Code の、すべての確認を飛ばす権限モード |
| trailer | git のコミットメッセージ末尾の `キー: 値` の行（例: `Co-authored-by:`） |
| AI 利用節 | PR 本文の「## AI 利用」節。ツールとモデル、エージェントに渡した情報の区分、人が確かめたことを書く |
| レビュー観点ファイル | reviewer と Codex レビューが読む観点の一覧（`docs/review/viewpoints.md`）。テンプレートには普遍的な観点だけを置き、プロジェクトごとに行を足す |
| code_scanning 規則 | GitHub の ruleset の規則の 1 つ。指定したツール（CodeQL）の指摘が閾値以上ならマージを止める |
| perFile | vitest のカバレッジ閾値を、全体ではなくファイルごとに当てる設定 |

## スコープ

- AGENTS.md に「作業を止める条件」節を足す（1.7.6, 2.1.3）。ADR-0015 に Stop フックの 3 回との違いを書く
- Claude Code: `disableBypassPermissionsMode: "disable"` と、Read の deny に `.env.development`・`.env.staging`・`.env.production`・`.env.test`・`secrets/**`・`~/.aws/**`・`~/.ssh/**` を足す（2.3.2）。deny は allow で穴を開けられないため `.env.*` とは書かず、代表的な名前を並べる（`.env.example` を読めるようにするため。残りは guard-secrets フックが拾う）
- Codex: 権限プロファイルで `~/.aws` と `~/.ssh` を deny（2.3.2）
- guard-secrets フック: Bash などのコマンドに `~/.aws`・`~/.ssh` のパスが現れたら止める（`aws` コマンドや `.aws-sam` は止めない）。2026-12-28 に追加（@om0cha）
- ruleset に CodeQL の `code_scanning` 規則（security alerts が high 以上、alerts が errors で止める）を足す（2.3.6）
- PR テンプレートに AI 利用節を足し、pr-check で空でないかを確かめる。AGENTS.md に trailer の約束を 1 行書く（1.4.3）
- レビュー観点ファイルを作り、reviewer と Codex レビューがそれを読む。観点はシステム開発共通・クラウド・データ管理の普遍的なものに限る（2.3.7）
- dependency-review の拒否一覧を広げ、PR に要約を出す（1.6.8）。拒否一覧は「絶対に使わないライセンスを止める柵」と位置付け、一覧にないものと判定できないものは PR の要約とレビューで拾う
- vitest で `infra/cdk/lib/` のカバレッジを測り、perFile の閾値（行 80%）を置く（1.6.5）
- ADR を 1 本: ガイドブックとの対応表と、意図的に違う点（ブランチへの `git push` を許す、`curl` / `wget` を拒否しない、sandbox を入れない、会話記録の保持日数をテンプレートで決めない）。ライセンスの拒否一覧と PR での開示の役割分担、`deny-licenses` が非推奨になった理由、削除されたら許可一覧へ移ることも書く
- `docs/getting-started.md` に、会話記録を長く残したいなら個人設定で `cleanupPeriodDays` を長くする、と書く

## スコープ外

- sandbox（P7）、SBOM、Bash 実行ログ、ライセンス検査の 3 段階化（見送り）
- ブランチ戦略（git-flow）（別途相談）
- managed-settings の配布（組織の判断）

## 受け入れ条件

| # | Given（前提） | When（操作） | Then（結果） | 確かめ方 |
| --- | --- | --- | --- | --- |
| 1 | AGENTS.md | 読む | 「作業を止める条件」節があり、同じ方針で 2 回失敗・仕様にない判断・本番や秘密情報・テストの期待値の変更、の 4 条件がある。全体が 100 行前後（110 行以下） | pytest（見出しと行数） |
| 2 | `.claude/settings.json` | 読む | `permissions.disableBypassPermissionsMode` が `"disable"` | pytest |
| 3 | `.claude/settings.json` | 読む | deny に `Read(./.env.development)`・`.env.staging`・`.env.production`・`.env.test`、`Read(./secrets/**)`、`Read(~/.aws/**)`、`Read(~/.ssh/**)` がある | pytest |
| 4 | `.claude/settings.json` | `.env.example` を Read する | 読める（`.env.example` に当たる Read の deny がない） | pytest |
| 5 | `.codex/config.toml` | 読む | `template-dev` の filesystem で `~/.aws` と `~/.ssh` が `deny` | pytest |
| 6 | `github_settings.py` | ruleset の本文を作る | `code_scanning` 規則があり、ツール CodeQL、`security_alerts_threshold` が `high_or_higher`、`alerts_threshold` が `errors` | pytest |
| 7 | PR 本文に AI 利用節がない、または中身が空 | pr-check を走らせる | 失敗し、AI 利用節を埋めるよう表示する | pytest |
| 8 | PR 本文の AI 利用節が埋まっている | pr-check を走らせる | AI 利用節について何も言わない | pytest |
| 9 | Dependabot の PR | pr-check を走らせる | AI 利用節を求めない | pytest |
| 10 | `docs/review/viewpoints.md` | 読む | システム開発共通・クラウド・データ管理の 3 つの表があり、「該当しない観点は書かない」と書いてある | pytest（見出し） |
| 11 | reviewer の定義と codex-review.yml | 読む | どちらも `docs/review/viewpoints.md` を読むよう指示している | pytest |
| 12 | dependency-review.yml | 読む | 拒否一覧に GPL-2.0-only、GPL-2.0-or-later、GPL-3.0-only、GPL-3.0-or-later、AGPL-3.0-only、AGPL-3.0-or-later、SSPL-1.0 があり、`comment-summary-in-pr` が `always`、ジョブに `pull-requests: write` がある | pytest + zizmor |
| 13 | `infra/cdk/lib/` にテストのないスタックのファイルがある | `mise run check` | vitest のカバレッジ閾値で落ちる | 手で確かめる（一時ファイル） |
| 14 | 今のテンプレート | `mise run check` | 通る | CI |
| 15 | ADR | 読む | ガイドブックとの対応表と、意図的に違う 4 点が理由付きで書いてあり、状態が accepted | 目視 |
| 16 | Windows の Claude Code | `~/.aws/config` を Read させる | 拒否される | 手で確かめる（Windows 実機） |
| 17 | ADR | 読む | ライセンスの拒否一覧と PR での開示の役割分担、`deny-licenses` が非推奨になった理由（出典付き）、削除されたときの移行先（許可一覧）が書いてある | 目視 |
| 18 | guard-secrets フック | Bash で `cat ~/.aws/config` や `Get-Content C:\Users\me\.ssh\id_ed25519` を実行しようとする | 拒否される。`aws s3 ls --profile ...` と `sam build --build-dir .aws-sam/build` は拒否されない | pytest |
