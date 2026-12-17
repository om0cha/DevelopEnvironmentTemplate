---
status: accepted
date: 2026-12-17
deciders: [om0cha]
---

# 0012. エージェント層は「地図・仕組み・計測」の 3 つで組む

## 背景と課題

ADR-0006 で AGENTS.md と `.agents/skills/` を正本にすると決めました。
P4 では、両ハーネス（Claude Code / Codex）が同じ規約で動き、失敗から学び、スキルを定量的に棚卸しできる形を具体化します。

## 判断の軸

- 守らせたいことは、指示文より permissions・hook・検査で機械的に強制する
- ハーネス固有の設定は薄く保ち、ロジックは `scripts/` の Python（標準ライブラリのみ）に置く
- スキルの良し悪しを数字で比べられる

## 検討した選択肢

1. 指示（AGENTS.md）+ 強制（permissions / hook / check）+ 計測（eval / 利用ログ）を分けて持つ
2. 長い AGENTS.md に規約をすべて書き、hook は使わない
3. 外部のフレームワーク（スキル管理・評価のツール）を導入する

## 決定

選択肢 1 を採用する。

| 層 | 置き場所 | 内容 |
| --- | --- | --- |
| 地図 | `AGENTS.md`（上限 120 行）, `CLAUDE.md`（`@AGENTS.md` + 差分） | コマンド・流れ・置き場所・禁止事項・学習ループ |
| 強制 | `.claude/settings.json` の permissions | `.env` / `mise.local.toml` の読み書き、deploy / destroy / 削除系、force push を拒否 |
| 強制 | hook `guard-secrets`（PreToolUse） | Bash 経由も含め、秘密ファイルに触れる操作を拒否する（permissions の二重化） |
| 強制 | hook `stop-check`（Stop） | 変更があれば `check:fast` を回し、落ちていたら最大 3 回まで直させる（ADR-0015） |
| 文脈 | hook `session-start` | ブランチ・未コミットの変更・進行中の exec-plan を最初に渡す |
| 強制 | `.codex/config.toml` | 権限プロファイル（作業ツリーに書き込み可、秘密ファイルは deny、通信なし）、秘密らしい環境変数を渡さない（ADR-0013 で更新） |
| 計測 | `mise run skills:eval` | evals.json のケースをヘッドレス実行し、judge が基準ごとに判定。合格率・トークン・時間を記録 |
| 計測 | hook `log-skill` → `.logs/skill-usage.jsonl`, `mise run skills:usage` | 使われていないスキルを棚卸しの候補に出す |
| 整合 | `mise run check` の `agents` | `.claude/skills/` が最新か、frontmatter と evals（`[critical]` 必須）が揃っているか、AGENTS.md の行数 |

- hook は `mise x -- python scripts/agent_hooks.py <コマンド>` で呼ぶ。Mac / Windows（Git Bash）で同じに動き、
  mise の版と環境変数が効く。作業を止めないよう、想定外の入力では何もしない
- スキルは 4 つから始める: `spec`, `tdd`, `retro`, `adr-new`。サブエージェントは `reviewer` だけ

### 結果

- 良い点: 規約違反の多くが指示ではなく仕組みで止まる。スキルの変更の良し悪しを合格率で比べられる
- 悪い点: hook は対象のツール呼び出しのたびに起動する（1 回あたり数百 ms）。eval は API の利用料がかかる
- 未検証（サインインしたハーネスがない環境で作ったため）:
  - `skills:eval` の実走と、Claude の `Skill` ツールの PostToolUse 入力の項目名（`skill` を想定）
  - Codex の hook でスキル利用を記録できるか（記録できない場合は Codex 側の利用回数が 0 に見える）
- 見直す条件: hook の遅さが気になったとき（`if` で対象を絞る）、ハーネスがスキル利用の記録を標準で持ったとき

## 参考（2026-12-17 確認）

- [Claude Code hooks reference](https://code.claude.com/docs/en/hooks.md)
- [Codex Advanced Configuration](https://learn.chatgpt.com/docs/config-file/config-advanced.md)
- [Codex Build skills](https://learn.chatgpt.com/docs/build-skills.md)
