# 調査: P6 テンプレートとして配布できるようにする（#14）

この調査と仕様は、P6 の前半（`mise run init` と、Databricks を外す試し）を扱う。
後半（CDK と CloudFormation を外す、`docs/getting-started.md`、Template repository の設定、実機確認）は、前半の結果を見て別の spec にする。

## 関係するコード・データ

Databricks に関わる設定は、今は次の場所にある。Databricks のコード（Bundle）はまだない。

| 場所 | 何をしているか | 今回の関わり |
| --- | --- | --- |
| `mise.toml` `[tools]` | `databricks-cli = "1.31.0"` を入れる | 外す |
| `mise.toml` `[env]` | `DATABRICKS_CONFIG_PROFILE = "devenv-dev"` | 外す |
| `mise.local.toml.example` | 個人のプロファイル名の例 | 外す |
| `.agents/policy.toml` | `databricks bundle deploy/destroy/run` の禁止、`databricks * delete*` の拒否 | 外す。`agents:sync` で `.claude/settings.json` と `.codex/rules/` も消える |
| `scripts/doctor.py` | Databricks CLI の版と、プロファイルの有無を見る | 外す |
| `.gitignore` | `.databricks/` | 外す |
| `.env.example` | `DATABRICKS_TOKEN` を置かない旨のコメント | 外す |
| `README.md` | セットアップ手順（`databricks auth login`）、構成図の `databricks/`（まだないフォルダ） | 手順は外す。構成図からは消す。前提の表の「Databricks」の語は説明なので残す |
| `AGENTS.md` | 「AWS / Databricks はプロファイル」「AWS や Databricks のリソースを変更しない」 | 残す（文の一部で、行単位の印を付けられない。動作に関わらない） |
| `pyproject.toml` / `package.json` | `name = "app"` / `devenv-template` | プロジェクト名で書き換える |
| `src/app/`, `tests/test_smoke.py`, `AGENTS.md`, tdd スキルの eval | パッケージ `app` とそのパス | パッケージ名に合わせて書き換える |

## 事実

- `mise.toml` と `.agents/policy.toml` は TOML、`.gitignore` と `.env.example` は `#` コメントが使える。README と AGENTS.md は Markdown（`<!-- -->`）。
  JSON（`.claude/settings.json`）は生成物なので、元の `policy.toml` を直せば `agents:sync` で追従する
- doctor のプロファイル検査は、環境変数がなければ飛ばす作りになっている。ツールの一覧（`TOOLS`）は固定の配列
- Python 3.12 を選んだ理由（Databricks Runtime 18 LTS）は ADR-0003 とコメントに残っている。判断の経緯なので消さない（推測: 消すと版を上げてよいか分からなくなる）
- `docs/adr/` と `docs/specs/` は経緯の記録。Databricks の語が残っていても動作には関わらない

- uv_build はパッケージのフォルダを `pyproject.toml` の `name` から決める（`sales-etl` → `src/sales_etl/`）。名前だけ変えると `uv sync` が失敗する

## 制約

- `scripts/` は標準ライブラリだけで書く（AGENTS.md）。対話は `input()` で行い、Mac と Windows で同じに動く
- 外したあとも `mise run check` の 15 検査が通ること。検査を弱めない

## 未解決の疑問

- [x] プロジェクト名で `src/app` のパッケージ名まで変えるか → 変える（上の uv_build の制約のため。2026-12-19 に本人へ説明）
- [x] ADR と過去の spec にある「Databricks」の語 → 残す（本人の回答）
