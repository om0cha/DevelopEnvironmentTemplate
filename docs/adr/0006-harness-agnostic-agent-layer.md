---
status: accepted
date: 2026-12-16
deciders: [om0cha]
---

# 0006. エージェント設定は AGENTS.md と .agents/skills を正本にする

## 背景と課題

Claude Code と Codex の両方を使います。指示ファイルとスキルをハーネスごとに書くと、
内容がずれて片方だけ古くなります。

## 判断の軸

- 1 か所の変更で両ハーネスに反映されること
- 特定ハーネスの読み込み仕様の変化に強いこと
- Windows で壊れないこと（ADR-0005）

## 検討した選択肢

1. `AGENTS.md` と `.agents/skills/` を正本にし、Claude 側は import と同期タスクで追従させる
2. `CLAUDE.md` と `.claude/skills/` を正本にし、Codex 側へ同期する
3. シンボリックリンクで同じファイルを両方から見せる

## 決定

選択肢 1 を採用する。

- `AGENTS.md`（Codex が読む）を正本にし、約 100 行の地図に留める
- `CLAUDE.md` は `@AGENTS.md` を import し、Claude 固有の差分だけを書く
- スキルは `.agents/skills/`（Codex の探索パス）を正本にし、`mise run agents:sync` で `.claude/skills/` へ複製する。
  CI で両者の差分を検査する

### 結果

- 良い点: 規約の変更が 1 か所で済む。ハーネスを追加するときもアダプタを足すだけで済む
- 悪い点: `.claude/skills/` は生成物になる。直接編集すると CI で落ちる
- 見直す条件: 両ハーネスが同じパスからスキルを読むようになった場合（同期タスクを廃止する）

## 参考（2026-12-16 確認）

- Claude Code は CLAUDE.md がないフォルダでのみ AGENTS.md を読む。Bedrock 経由などでは効かないため、明示 import を正とする
  （[InfoWorld](https://infoworld.com/article/4224410/claude-code-now-also-accepts-instructions-in-openais-agents-md-format.html)）
- Codex は `.agents/skills` を CWD からリポジトリルートまで探索する（[Codex Skills](https://learn.chatgpt.com/docs/build-skills.md)）
- Claude Code は `.claude/skills/` から読む（[Claude Code Skills](https://code.claude.com/docs/en/skills)）
