# 調査: ガイドブック準拠（#28）

デジタル庁「AI 駆動開発実践ガイドブック」（DS-930、2026-12-17 版 1.0）の章番号で参照する。
評価の全体は Issue #28 のリンク先。ここには実装に関わる事実だけを書く。

## 関係するコード・データ

| 場所 | 何をしているか | 今回の関わり |
| --- | --- | --- |
| `AGENTS.md` | 規約の正本（82 行） | 「作業を止める条件」節を足す。「学習ループ（同じ失敗を 2 回しない）」は事後の仕組み化で、作業中の停止とは別 |
| `scripts/agent_hooks.py` | Stop フックが `check:fast` の失敗を最大 3 回直させる（`MAX_STOP_RETRIES = 3`, ADR-0015） | 回数は変えない。ADR-0015 に数えるものの違いを書く |
| `.claude/settings.json` | permissions（Read の deny は手書き、Bash の deny / ask は `.agents/policy.toml` から生成）と hooks | `disableBypassPermissionsMode` と Read の deny を足す |
| `scripts/agent_policy.py` | policy.toml → Claude の `Bash(...)` と Codex の rules。`Bash(` 以外の deny には触れない | 変えない（Read の deny は生成の対象外のまま） |
| `.codex/config.toml` | 権限プロファイル `template-dev`。作業ツリー内の `.env` 等を deny、ネットワーク無効 | ホームの `~/.aws`・`~/.ssh` を deny に足す |
| `scripts/github_settings.py` | ruleset の rules は deletion / non_fast_forward / pull_request / required_status_checks の 4 つ | `code_scanning` 規則を足す |
| `.github/pull_request_template.md`, `scripts/pr_check.py` | 節「意図・変更・テスト・振り返り」が埋まっているかを検査。Dependabot は除外 | 「AI 利用」節を足す |
| `.claude/agents/reviewer.md`, `.github/workflows/codex-review.yml` | 観点は AGENTS.md 違反・テスト・ADR・Mac/Windows 差 | 2.3.7 の観点を足し、観点を 1 ファイルにまとめる |
| `.github/workflows/dependency-review.yml` | `deny-licenses: GPL-3.0-only, AGPL-3.0-only`、`fail-on-severity: high` | 拒否一覧を広げ、PR に要約を出す |
| `infra/cdk/vitest.config.ts`, `scripts/check.py` | vitest 5.1.2。カバレッジの設定なし | v8 カバレッジと perFile の閾値 |

## 外部の仕様（確認日 2026-12-21）

- Claude Code の `permissions.disableBypassPermissionsMode`、`attribution`、`cleanupPeriodDays` は、どの設定ファイルにも書ける（[settings reference](https://code.claude.com/docs/en/settings-reference) の Scope が「Any file」）
- `deny` ルールはプロジェクトの信頼（trust）を待たずに効く。`allow` は信頼の後（[settings](https://code.claude.com/docs/en/settings)）
- Claude Code の Bash sandbox は macOS・Linux・WSL2 のみで、Windows ネイティブは対象外（[sandboxing](https://code.claude.com/docs/en/sandboxing)）。今回は扱わない
- Codex の権限プロファイルは `"~/.ssh" = "deny"` のようにホームからのパスを書ける。deny は write / read より優先（[permissions](https://learn.chatgpt.com/docs/permissions)）
- dependency-review-action の `deny-licenses` は「次のメジャーで削除の可能性がある非推奨」。`allow-licenses` と併用不可。判定できないライセンスは知らせるだけで失敗にしない。`comment-summary-in-pr`（`always` / `on-failure` / `never`）には `pull-requests: write` が要る（[README](https://github.com/actions/dependency-review-action)）

## 制約

- Mac と Windows ネイティブの両方で動くこと（ADR-0005）
- リポジトリ設定はエージェントが変えない。`github:settings -- --apply` は人が流す（ADR-0013）
- 公開リポジトリ。ruleset の `code_scanning` 規則は Free プランの public で使える（推測。適用時に確かめる）

## 未解決の疑問

- [x] `deny-licenses` の非推奨をどう扱うか → 拒否一覧のまま入れる（2026-12-21, @om0cha）。非推奨は v4.7.2 の #958。理由は [Issue 938](https://github.com/actions/dependency-review-action/issues/938) の提案で「拒否一覧は copyleft の変種や商用系を書き漏らしやすく、リスクを少ししか減らさない」。コメントの多くは削除に反対。v5.0.0 / v5.0.1 では削除されていない
- [x] CDK のファイルごとの最低ラインの値 → 行 80%（2026-12-22, @om0cha）
- [ ] Claude Code の既定の commit trailer にモデル名が入るか（推測では入る。入らなければ `attribution.commit` は固定文字列なので、モデル名は PR の「AI 利用」節を正とする）
- [ ] `Read(~/.aws/**)` が Windows のホーム（`%USERPROFILE%`）で効くか（Windows の実機で確かめる）
