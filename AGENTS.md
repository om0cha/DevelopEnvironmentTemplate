# AGENTS.md

このリポジトリで作業するエージェント（Claude Code / Codex）向けの地図です。
詳細はリンク先を読んでください。ここには「毎回守ること」と「どこを見るか」だけを書きます。

## まず実行するコマンド

すべて `mise run <task>` から呼びます。ツールを直接呼ばないでください（版と環境変数がずれるため）。

| やりたいこと | コマンド |
| --- | --- |
| 環境の確認 | `mise run doctor` |
| 変更の検査（数秒） | `mise run check:fast` |
| すべての検査（CI と同じ） | `mise run check` |
| 自動修正 | `mise run fmt` |
| テストだけ | `mise run test` |
| スキルを `.claude/skills/` へ同期 | `mise run agents:sync` |

検査の結果は失敗箇所と直し方だけが出ます。全出力は `.logs/check/<検査名>.log` にあります。
作業の区切りごとに `mise run check:fast`、PR を出す前に `mise run check` を通してください。

## 作業の流れ

1. **チケット**: GitHub Issue が入口。Issue 番号のない作業は始めない（誤字修正を除く）
   着手したら `docs/specs/viewpoints.md` の観点で要件を質問し、回答を Issue 本文の「要件の整理」節に書き戻す（`spec` スキル）
2. **調査**: `docs/specs/_template/` の `research.md` と `spec.md` を `docs/specs/<Issue番号4桁>-<slug>/` に複製し、`research.md` に既存コード・制約を書く
3. **仕様**: 同じ場所の `spec.md` に受け入れ条件（Given / When / Then）。**人の承認を待つ**
4. **計画**: `plan.md` と `tasks.md`（テストリスト）
5. **テスト駆動**: `tasks.md` のテストを 1 つ選び、失敗するテストを書いてから実装する
6. **PR**: タイトルは Conventional Commits。本文はテンプレートの節（意図・変更・テスト・振り返り・AI 利用）と `Closes #<番号>`。`pr-check` が確かめる
7. **振り返り**: 手戻りや誤りがあれば `retro` スキルで仕組みに落とす（下の「学習ループ」）

小さな変更（誤字・依存更新）は Issue に `no-spec` ラベルを付け、2〜4 を省けます。
複数セッションにまたがる作業は `docs/exec-plans/active/` に進捗を書き戻してから区切ります。

## 置き場所

| 置くもの | 場所 |
| --- | --- |
| なぜ・何を作るか | GitHub Issue |
| どう作るか・どこまでできたか | `docs/specs/`, `docs/exec-plans/` |
| なぜそう決めたか（覆しにくい判断） | `docs/adr/`（`adr-new` スキル） |
| Python のコード / テスト | `src/app/` / `tests/` |
| AWS CDK（TypeScript） | `infra/cdk/`（テストは `infra/cdk/test/`） <!-- stack-line:cdk --> |
| 素の CloudFormation / SAM | `infra/cfn/`（cfn-lint が検査する） <!-- stack-line:cfn --> |
| 補助スクリプト（標準ライブラリのみ） | `scripts/` |
| スキルの正本 | `.agents/skills/<名前>/SKILL.md`（`.claude/skills/` は生成物） |

## 必ず守ること

- **秘密情報**: `.env` と `mise.local.toml` を読まない・書かない・表示しない。
  秘密の値はコードにもログにも書かない。AWS / Databricks はプロファイル（SSO / OAuth）を使う
- **本番に触れない**: `cdk deploy` / `cdk destroy`、AWS や Databricks のリソースを変更・削除するコマンドは実行しない。
  デプロイは CI か人が行う。読み取り（`describe` / `list` / `cdk synth` / `cdk diff`）は可
- **git**: main に直接 push しない。force push しない。コミットは Conventional Commits
  エージェントのコミットは末尾に `Co-authored-by: <ツールとモデル> <メール>` を付け、PR の「AI 利用」節を埋める
- **検査を弱めない**: テストの skip、lint 規則の無効化、cdk-nag の acknowledge は、理由をコードと PR に書いたときだけ
- **生成物を直接編集しない**: `.claude/skills/`, `.codex/rules/`, `cdk.out/`, lockfile。止めるコマンドの正本は `.agents/policy.toml`
- **Mac と Windows の両方で動かす**: パスは `pathlib` / `path`、改行は LF、シェル固有の構文に頼らない
  外部コマンドは `shutil.which` で場所を決めてから `subprocess` に渡す（Windows の pnpm などは `.cmd`）。
  対話するタスクは mise.toml で `interactive = true`。git 管理下のファイルは `newline="\n"` で書く（Windows の既定は CRLF）。
  子プロセスの出力は `errors="replace"` で読む（日本語版 Windows は cp932 で出すことがある）

## 作業を止める条件

次のどれかに当たったら、それ以上進めずに状況と選択肢を書いて人に判断を仰ぐ（ガイドブック 1.7.6。ADR-0018）。

- 同じ方針で 2 回直して通らない（3 回目は同じ方針で試さない。前提を疑う）
- 仕様（`spec.md`）や Issue にない判断が要る
- 本番・秘密情報・権限設定に触れそうになる
- テストの期待値や検査の規則を変えたくなる

## スタックの前提

- Python 3.12（Databricks Runtime 18 LTS に合わせる）。型は pyright strict、lint / 整形は ruff
- CDK は TypeScript（strict）。テストは vitest + `aws-cdk-lib/assertions`。cdk-nag の AwsSolutions が synth で走る <!-- stack-line:cdk -->
- パッケージは uv（Python）と pnpm（Node）。`pip` / `npm` は使わない

## 学習ループ（同じ失敗を 2 回しない）

失敗や手戻りに気づいたら、次の順により機械的な仕組みへ落とします。

1. この AGENTS.md に 1 行足す（約 100 行を超えそうなら `docs/` かスキルへ移す）
2. 既存スキルを更新する → 3. 新しいスキルを作る → 4. lint / テスト / hook で強制する

AGENTS.md とスキルの変更もコードと同じく PR で入れます。スキルを変えたら `mise run skills:eval -- <名前>` を通します。

## 参考

- 設計の考え方とタスク一覧: [README.md](README.md)
- docs の使い分け: [docs/README.md](docs/README.md)
- 判断の記録: [docs/adr/](docs/adr/README.md)
