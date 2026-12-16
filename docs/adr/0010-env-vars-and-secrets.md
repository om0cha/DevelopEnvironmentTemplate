---
status: accepted
date: 2026-12-16
deciders: [om0cha]
---

# 0010. 環境変数はリポジトリ内で定義し、認証情報はプロファイルに任せる

## 背景と課題

環境変数はリポジトリの中だけで定義し、人もエージェントも同じ値を使えるようにしたい。
一方で、秘密情報を git に入れたり、エージェントに長期の認証情報を渡したりはしたくありません。

## 判断の軸

- 値の置き場所が種類ごとに 1 つに決まっていること
- 秘密情報が git に入らないこと、入っても検出できること
- エージェントに渡る認証情報が短命で、権限が絞られていること

## 検討した選択肢

1. mise の `[env]` + git 管理外の `.env` / `mise.local.toml`。AWS と Databricks はプロファイル（SSO / OAuth）
2. 秘密情報を sops + age で暗号化してコミットする
3. fnox でタスクごとに必要な秘密だけを渡す

## 決定

選択肢 1 を採用する。

| 種類 | 置き場所 | git |
| --- | --- | --- |
| 秘密でない共通の既定値 | `mise.toml` の `[env]` | 管理する |
| 個人ごとの値（プロファイル名など） | `mise.local.toml`（雛形 `mise.local.toml.example`） | 管理しない |
| アプリの秘密の値 | `.env`（雛形 `.env.example`） | 管理しない |
| AWS の認証情報 | `aws configure sso` のプロファイル（`AWS_PROFILE` で選ぶ） | 書かない |
| Databricks の認証情報 | `databricks auth login` の OAuth プロファイル（`DATABRICKS_CONFIG_PROFILE` で選ぶ） | 書かない |

- `.env` の値はタスク出力で `[redacted]` に置き換える（`redact = true` と `redactions`）。暗号化ではない
- gitleaks で履歴を検査する（`mise run secrets:scan`）。コミット前の検査は git hook（ADR-0011）、push 時の検査は P5 の Push protection
- `mise run doctor` が `.env` / `mise.local.toml` の誤コミット、`.env` のキー不足、プロファイルの有無を検査する

### 結果

- 良い点: 導入コストがほぼない。AWS / Databricks の認証は短命なトークンになり、ファイルに長期キーが残らない
- 悪い点: mise が注入した値はプロセスの環境変数として見えるため、エージェントは `env` で読める。
  「読ませない」ではなく「短命・低権限の値だけを渡す」で守る。`.env` ファイル自体の読み取りは P4 で拒否する
- 見直す条件: チームで秘密情報を共有する必要が出たとき（選択肢 2 か 3 へ移る）

## 選択肢の比較

### 選択肢 2（sops + age）

- 良い: 暗号化した秘密をチームで共有できる
- 悪い: 鍵の配布と管理が必要。読み込んだ時点で平文になる点は選択肢 1 と同じ

### 選択肢 3（fnox）

- 良い: タスクごとに必要なキーだけを渡せる
- 悪い: 2026-12 時点で実験的機能

## 参考

- [mise Secrets](https://mise.jdx.dev/environments/secrets/)（2026-12-16 確認）
