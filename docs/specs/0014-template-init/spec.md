# 仕様: P6 テンプレートとして配布できるようにする（#14）

状態: 承認待ち <!-- 人が承認したら「承認済み（YYYY-MM-DD, @名前）」に書き換える。承認前に plan と実装へ進まない -->

## 背景

Issue #14 と、その「要件の整理（2026-12-18）」節を参照。この仕様は P6 の前半を扱う。

## スコープ

- `mise run init`（`scripts/init.py`）。聞くのはプロジェクト名と、外すスタックの 2 つ
- プロジェクト名から Python のパッケージ名を作り（ハイフンを `_` に）、`src/app/` の名前と `import` も変える。
  uv_build はパッケージ名を `pyproject.toml` の `name` から決めるため、名前だけ変えるとビルドが失敗する
- スタックの印: 外せる設定の前後に `>>> stack:<名前>` と `<<< stack:<名前>` のコメントを付ける。init は印の間を消す
- 最初のスタックとして `databricks` に印を付ける（research.md の表の場所すべて）
- CI（bootstrap）に、Databricks を外してから `mise run check` を回すジョブを足す

## スコープ外

- CDK と CloudFormation を外すこと（P6 後半の別 spec）
- `docs/getting-started.md`、Template repository の設定、実機確認（P6 後半）
- 既存リポジトリへの導入、外部スキルの版固定、Copier（Issue の「やらないこと」）

## 受け入れ条件

1. **Given** テンプレートを複製した直後 **When** `mise run init` を実行し、プロジェクト名に `sales-etl`、外すスタックに `databricks` と答える
   **Then** `pyproject.toml` と `package.json` の名前、README の見出しが `sales-etl` になり、`src/app/` が `src/sales_etl/` に、`import app` が `import sales_etl` になり、Databricks の印の間がすべて消える
   （ADR と `docs/specs/` の中の「Databricks」の語は経緯なので残す）
2. **Given** 1 のあと **When** `mise run agents:sync` の結果を見る（init が最後に呼ぶ）
   **Then** `.claude/settings.json` と `.codex/rules/` から Databricks のコマンドの規則が消えている
3. **Given** 1 のあと **When** `mise install` と `mise run doctor` を実行する
   **Then** Databricks CLI を入れず、Databricks のプロファイルも検査しない
4. **Given** 1 のあと **When** `mise run check` を実行する **Then** 15 検査すべて通る
5. **Given** 引数 `--name sales-etl --remove databricks --yes` **When** `mise run init` を実行する
   **Then** 何も聞かずに 1 と同じ結果になる
6. **Given** 開始の印だけがあり、終了の印がないファイル **When** init を実行する
   **Then** どのファイルも書き換えずに、ファイル名と行番号を示して失敗する
7. **Given** 存在しないスタック名（例: `--remove dbx`） **When** init を実行する
   **Then** 外せるスタックの一覧を示して失敗する
8. **Given** PR **When** CI が走る **Then** Databricks を外した状態の `mise run check` が ubuntu で走り、落ちたら PR が落ちる
9. **Given** この変更 **When** `mise run check` を実行する **Then** 15 検査すべて通る（init を実行しない状態で、今の動作が変わらない）
