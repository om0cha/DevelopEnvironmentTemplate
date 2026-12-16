---
status: accepted
date: 2026-12-16
deciders: [om0cha]
---

# 0007. チケットは GitHub Issues、中身はリポジトリのファイル

## 背景と課題

チケット駆動で開発します。チケットを GitHub Issues に置くか、リポジトリ内のファイルを正本にするかを決める必要がありました。
GitHub だけに置くと「GitHub も見に行く必要がある」手間があります。

## 判断の軸

- 正本が 1 つに定まること（二重管理で最新が分からなくならないこと）
- PR・CI・Projects ボードとの連携
- エージェントが低コストで読めること

## 検討した選択肢

1. チケットは GitHub Issues + Projects、仕様・計画はリポジトリのファイル（Issue 番号で結ぶ）
2. ファイルを正本にし、GitHub Issue へ片方向でコピーする
3. ファイル正本の Issue トラッカー（beads など）

## 決定

選択肢 1 を採用する。

- 状態・担当・議論・PR との紐付けは GitHub Issue に置く
- 調査・仕様・計画・テストリストは `docs/specs/<Issue番号>-<slug>/` に置く
- エージェントは `gh issue view` で Issue を読む

### 結果

- 良い点: PR マージ時の自動クローズ、Projects ボード、`@claude` による Actions 起動が使える
- 悪い点: チケットの確認に GitHub を見る必要がある
- 見直す条件: エージェントの並列作業が増え、ファイル正本のトラッカーのほうが依存管理で有利になった場合

## 選択肢の比較

### 選択肢 2（ファイル正本 + GitHub へコピー）

- 悪い: GitHub 上のコメントやラベル変更がファイルに戻らず、どちらが最新か分からなくなる

### 選択肢 3（beads など）

- 良い: git で管理でき、依存関係から「着手できる作業」をエージェントに渡せる
- 悪い: まだ標準とは言えず、GitHub Issues との同期が公式に用意されていない（2026-12-16 時点）

## 参考

- [Beads: A Git-Friendly Issue Tracker for AI Coding Agents](https://betterstack.com/community/guides/ai/beads-issue-tracker-ai-agents.md)（2026-12-16 確認）
