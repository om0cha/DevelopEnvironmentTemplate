---
status: accepted
date: 2026-12-16
deciders: [om0cha]
---

# 0002. リポジトリ構成と docs を記憶の正本にする

## 背景と課題

テンプレートは Python・CDK（TypeScript）・CloudFormation・Databricks を扱い、
人とエージェントが同じ構成を前提に作業します。置き場所が曖昧だと、エージェントは
毎回探索に文脈を使い、誤った場所にファイルを作ります。

## 判断の軸

- 置き場所が名前から推測できること
- 使わないスタックを丸ごと削除できること
- エージェントの指示ファイル（AGENTS.md）を短く保てること

## 検討した選択肢

1. 言語・スタック別のトップレベル（`src/`, `infra/`, `databricks/`）+ `docs/` を記憶の正本にする
2. 機能別のモノレポ（`packages/<feature>/` に各スタックを同居）
3. 知識を AGENTS.md に集約する

## 決定

選択肢 1 を採用する。

```text
src/            Python パッケージ（uv workspace）
tests/          Python テスト
infra/cdk/      AWS CDK アプリ（TypeScript）
infra/cfn/      素の CloudFormation テンプレート
databricks/     Declarative Automation Bundles
docs/specs/         Issue ごとの research / spec / plan / tasks
docs/exec-plans/    複数セッションにまたがる計画（active / completed）
docs/adr/           判断の記録
docs/references/    エージェント向け参考資料
```

AGENTS.md は約 100 行の「地図」に留め、詳細は `docs/` とスキルに置く。
各ディレクトリは、それを使うフェーズで作る（空ディレクトリを先に作らない）。

### 結果

- 良い点: スタック単位で不要なものを削除しやすい。AGENTS.md が肥大化しない
- 悪い点: 1 つの機能が複数ディレクトリにまたがる。spec からのリンクで補う
- 見直す条件: 機能単位の独立デプロイが増え、機能別に分けたほうが変更範囲が閉じる場合

## 参考

- [Harness engineering（OpenAI）](https://openai.com/index/harness-engineering/): AGENTS.md を目次にし `docs/` を正本にする構成（2026-12-16 確認）
- [Advanced Context Engineering（HumanLayer）](https://humanlayer.dev/blog/advanced-context-engineering): 調査・計画をファイルに残す運用（2026-12-16 確認）
