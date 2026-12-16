---
status: accepted
date: 2026-12-16
deciders: [om0cha]
---

# 0003. mise を唯一の入口にし、uv と pnpm を使う

## 背景と課題

Mac と Windows の両方で、Python・Node・AWS CLI・Databricks CLI などの版をそろえる必要があります。
エージェントは「どのコマンドで何をするか」が一意でないと、誤ったコマンドを試行錯誤して文脈を消費します。

## 判断の軸

- Mac / Windows ネイティブの両方で動くこと
- ツールの版・環境変数・タスクを 1 か所で定義できること
- ローカルと CI で同じコマンドが使えること

## 検討した選択肢

1. mise（`[tools]` / `[env]` / `[tasks]`）+ uv + pnpm
2. asdf + Makefile + Poetry + npm
3. Dev Containers を必須にする

## 決定

選択肢 1 を採用する。人・エージェント・CI はすべて `mise run <task>` を使い、検証は `mise run check` に集約する。

- Python の依存は uv（`uv.lock`。パッケージが増えたら uv workspace にする）
- Node の依存は pnpm（厳密な lock と速度）
- AWS CLI v2・Databricks CLI・gh なども mise の `[tools]` で版を固定する

### 結果

- 良い点: clone → `mise install` → `mise run setup` で環境がそろう。CI も `jdx/mise-action` で同じ版を使える
- 悪い点: mise 自体の導入が前提になる。`mise run doctor`（P1）で導入状態を検査する
- 見直す条件: mise が Windows で必要なツールを扱えなくなった場合

## 選択肢の比較

### 選択肢 2（asdf + Makefile）

- 悪い: asdf と make は Windows ネイティブでの扱いが難しい

### 選択肢 3（Dev Containers 必須）

- 良い: 環境差がほぼなくなる
- 悪い: Windows ではファイル共有が遅く、IDE との統合も重い。自律実行用のサンドボックスとして P7 で任意導入する

## 参考

- [mise](https://mise.jdx.dev/)
- [uv](https://docs.astral.sh/uv/)
