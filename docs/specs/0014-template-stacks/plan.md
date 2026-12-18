# 計画: P6 後半 CDK と CloudFormation を外す、getting-started、Template 設定（#14）

## 方針

- 印の名前を「カンマで列べたスタック」に広げる。`>>> stack:cdk,cfn` は、列べたスタックがすべて外されたときだけ消える。開始と終了の名前は同じ並びで書く
- 1 行だけ消す印 `stack-line:<名前>` を足す。Markdown の表の行は、間にコメントの行を挟むと表が切れるため、行の末尾に `<!-- stack-line:cdk -->` と書く
- `stacks.toml`（リポジトリ直下）: テーブル名がスタック名（`"cdk,cfn"` も可）、`paths` に丸ごと消すパス。テーブル自体もそのスタックの印で囲み、外したら `stacks.toml` からも消える
- `template` はいつも外す。利用者が `--remove template` と書いたら失敗させる
- 書き込みの前に、`stacks.toml` のパスがすべてリポジトリの中に実在するかを確かめる
- init の最後に `uv lock` に加えて `pnpm install --lockfile-only` を回す
- 選ばなかった案: init.py にスタックごとのファイル一覧を持つ。スタックを足すたびに init.py を直すことになる

## 変更するファイル

| ファイル | 変更 |
| --- | --- |
| `scripts/init.py`, `tests/test_init.py` | 上の方針 |
| `stacks.toml` | 新規（cdk / cfn / cdk,cfn） |
| `infra/cfn/bucket.yaml` | 新規（S3 バケット 1 つ） |
| `.cfnlintrc.yaml` | templates の 2 行に印 |
| `scripts/check.py` | tsc・vitest・cdk-synth に `cdk`、cfn-lint に `cdk,cfn` の印 |
| `mise.toml`, `pnpm-workspace.yaml`, `.github/dependabot.yml`, `.agents/policy.toml`, `.gitignore` | CDK の行に印 |
| `scripts/github_settings.py` | `is_template` と外し方の必須チェックに `template`、environment `dev` に `cdk` の印 |
| `.github/workflows/bootstrap.yml` | init ジョブを外し方 4 通りの matrix にし、`template` の印 |
| `AGENTS.md`, `README.md`, `SECURITY.md`, `tdd` スキル | CDK と CloudFormation の説明に印。README に getting-started へのリンク |
| `docs/getting-started.md` | 新規 |

## 検証

- `mise run check:fast`（区切りごと）、`mise run check`（PR の前）
- 手元の複製で外し方 4 通りそれぞれ init → check
- CI の外し方 4 通りのジョブが緑

## リスクと戻し方

- 印の付け忘れは、複製で外したあとの check（CI）と、`tests/test_init.py` の ruff の検査で拾う
- 派生リポジトリで init の結果が気に入らなければ `git checkout .` と `git clean -fd`
