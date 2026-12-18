# 計画: P6 テンプレートとして配布できるようにする（#14）

## 方針

- `scripts/init.py`（標準ライブラリだけ）を `mise run init` から呼ぶ。対話は `input()`、非対話は `--name` / `--remove` / `--yes`
- 先に全ファイルを読んで印を検査し、壊れた印（閉じていない・名前が違う・入れ子）があれば何も書かずに失敗する。書き換えは検査が通ってから
- 印は行単位で探す。`>>> stack:<名前>` を含む行から `<<< stack:<名前>` を含む行までを消す。コメントの記号（`#` / `<!-- -->` / `//`）は問わない
- 対象は `git ls-files` の文字列ファイル。`docs/adr/` と `docs/specs/` は経緯の記録なので名前の書き換えをしない（印も付けない）
- パッケージ名: プロジェクト名のハイフンを `_` にしたもの。`src/app/` を移し、`.py` の `import app` / `from app` / `app.` と、文字列の `src/app/` を置き換える。最後に `uv lock` で lockfile を作り直す
- 最後に `agents_sync.py` を呼び、`.claude/settings.json` と `.codex/rules/` を作り直す
- CI: bootstrap に `init (without databricks)` ジョブ（ubuntu）を足す。使い捨てのチェックアウトで init → `mise install` → setup → doctor → check
- 選ばなかった案: スタックごとにファイル一覧を持つ（`init.py` に場所を書く）。足すたびに 2 か所を直すことになるので、印をファイルの中に置く

## 変更するファイル

| ファイル | 変更 |
| --- | --- |
| `scripts/init.py` | 新規 |
| `tests/test_init.py` | 新規（印の検査・削除、名前の置き換え、リポジトリの複製での通し） |
| `mise.toml` | `[tasks.init]`、Databricks の行に印 |
| `mise.local.toml.example`, `.env.example`, `.gitignore`, `.agents/policy.toml`, `scripts/doctor.py`, `README.md`, `AGENTS.md` | Databricks の行に印 |
| `.github/workflows/bootstrap.yml` | init のジョブ |
| `scripts/github_settings.py` | 必須チェックに init のジョブを足す |

## 検証

- `mise run check:fast`（区切りごと）、`mise run check`（PR の前）
- 手元の複製で `mise run init -- --name sales-etl --remove databricks --yes` → `mise run check`
- CI の init ジョブが緑

## リスクと戻し方

- init が派生リポジトリを壊したら、`git checkout .` と `git clean -fd` で戻せる（init は git 管理下のファイルだけを触る）。init の最初にその旨を表示し、未コミットの変更があれば止める
