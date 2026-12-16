---
status: accepted
date: 2026-12-16
deciders: [om0cha]
---

# 0008. Template repository で配布し、更新追従は Copier

## 背景と課題

このリポジトリを元に新しいプロジェクトをすぐ始められるようにしたい。fork と Template repository のどちらで配布するか、
また派生リポジトリへテンプレートの改善をどう届けるかを決める必要がありました。

## 判断の軸

- 派生リポジトリの履歴と公開範囲を自由にできること
- テンプレートの改善を後から取り込めること

## 検討した選択肢

1. GitHub Template repository（新規作成）+ Copier（既存リポジトリへの導入と更新追従）
2. fork
3. Template repository のみ

## 決定

選択肢 1 を採用する。

- 新規プロジェクトは「Use this template」で作る（履歴が切れ、private にもできる）
- 既存リポジトリへの導入と、テンプレート更新の取り込みは Copier（`copier update` で差分を確認してから適用）を P6 で整備する

### 結果

- 良い点: 派生リポジトリが独立する。改善の取り込み経路も持てる
- 悪い点: Copier 用の設定ファイルを保守する必要がある
- 見直す条件: 派生リポジトリが少なく、更新追従が不要と分かった場合（Copier を外す）

## 選択肢の比較

### 選択肢 2（fork）

- 悪い: 上流との関係が残り、public リポジトリの fork は private にできない
