---
status: accepted
date: 2026-12-17
deciders: [om0cha]
---

# 0011. 品質ゲートは 1 つのランナーに集約し、mise run check から呼ぶ

## 背景と課題

Python・TypeScript（CDK）・CloudFormation・Markdown / YAML / TOML と検査の種類が多い。
人・エージェント・git hook・CI がそれぞれ別の方法で検査を呼ぶと、結果が食い違い、
エージェントは大量のツール出力で文脈を消費してしまいます。

## 判断の軸

- ローカル・git hook・CI で同じ検査が同じ結果になること
- エージェントが読む出力が「失敗箇所と直し方」に絞られていること
- コミット前の検査が数秒で終わること
- Mac / Windows で同じように動くこと

## 検討した選択肢

1. 標準ライブラリだけの Python ランナー（`scripts/check.py`）に集約し、mise タスクと prek の hook から呼ぶ
2. mise タスクを検査ごとに並べ、`depends` でまとめる
3. 検査を pre-commit / prek の hook 定義に並べ、`prek run --all-files` を CI でも使う

## 決定

選択肢 1 を採用する。

| 入口 | 内容 |
| --- | --- |
| `mise run check` | すべての検査。CI（bootstrap.yml）も同じタスクを呼ぶ |
| `mise run check:fast` | 変更ファイルに関係する軽い検査だけ。synth と cfn-lint は省く |
| git hook（prek） | `check:fast --staged`（ステージ済みの変更だけ） |
| `mise run fmt` | 自動修正できるものを直す |

- 画面には失敗した検査ごとに、抜粋（最大 20 行）・直し方・全出力のパスだけを出す
- 全出力は `.logs/check/<検査名>.log`、結果の一覧は `.logs/check/summary.json`（git 管理外）
- ツールの版は uv（Python 製）と pnpm（Node 製）の lockfile、gitleaks は mise で固定する
- pyright は strict、coverage は下限 80%。cdk-nag（AwsSolutions）の指摘は synth を失敗させ、
  受け入れるときは `Validations.of(x).acknowledge()` に理由を書く

### 結果

- 良い点: 検査の追加は `scripts/check.py` の 1 か所で済む。CI とローカルの差がなくなる
- 悪い点: 独自ランナーの保守が要る。検査を直列に実行するため、全体の `check` は検査が増えるほど遅くなる
- 見直す条件: `check` が数分を超えたとき（並列化するか、CI でジョブを分ける）

## 選択肢の比較

### 選択肢 2（mise タスクを並べる）

- 良い: 独自コードがない。mise がタスクを並列に実行できる
- 悪い: 出力の要約や、変更ファイルによる絞り込みを検査ごとに書く必要がある

### 選択肢 3（hook 定義に並べる）

- 良い: pre-commit のエコシステムをそのまま使える
- 悪い: hook ごとに独立した環境を作るため、uv / pnpm の lockfile と版がずれやすい。CDK の synth のような重い検査は hook に向かない

## 参考

- [prek](https://github.com/j178/prek)（2026-12-17 確認）
- [cdk-nag v3 Migration](https://github.com/cdklabs/cdk-nag/blob/main/MIGRATION.md)（2026-12-17 確認）
