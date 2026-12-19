# テストリスト: P6 後半 CDK と CloudFormation を外す、getting-started、Template 設定（#14）

- [x] 受け入れ条件 1: `--remove cdk` の結果（`tests/test_init.py` の複製テスト、CI）
- [x] 受け入れ条件 2: `--remove cfn` の結果（同）
- [x] 受け入れ条件 3: `--remove cdk,cfn` の結果（同）
- [x] 受け入れ条件 4: `infra/cfn/` に cfn-lint がかかる（`mise run check`）
- [x] 受け入れ条件 5: 複数スタックの印は、すべて外したときだけ消える（`tests/test_init.py`）
- [x] 受け入れ条件 6: `stacks.toml` の不正なパスで、何も書かずに失敗する（`tests/test_init.py`）
- [x] 受け入れ条件 7: 何も外さなくても `template` の印は消える（`tests/test_init.py`）
- [x] 受け入れ条件 8: `github:settings` の表示に `is_template` がある / init 後はない（`tests/test_init.py`）
- [x] 受け入れ条件 9: CI の外し方 4 通りが必須チェック（`scripts/github_settings.py`。反映は人が `github:settings -- --apply`）
- [x] 受け入れ条件 10: 本人が Windows と Mac で 10 分以内（手で確かめた。下に記録）
- [x] 追加: `agents:sync` の生成物が Windows でも LF になる（`tests/test_agent_layer.py`。下の実機確認で CRLF になったため）
- [x] 受け入れ条件 11: init しない状態で `mise run check`
- [x] 追加: 1 行の印 `stack-line:` で、その行だけ消える（`tests/test_init.py`）
- [x] 追加: `--remove template` は失敗する（`tests/test_init.py`）
- [x] 追加: 消した跡に空行が重ならない（`tests/test_init.py`。外したあとの taplo・yamllint・markdownlint が落ちたため）
- [x] 追加: 外したあとの YAML が yamllint を通る（`tests/test_init.py` の複製テスト）

手元の `git clone` で外し方 4 通りそれぞれ init → `check` を通した（2026-12-19）:
`databricks` 15/15、`cdk` 12/12、`cfn` 15/15、`databricks,cdk,cfn` 11/11（外したスタックの検査は数に入らない）。

Windows 11（日本語版）の実機で `docs/getting-started.md` の手順 1〜3 を、エージェントが PowerShell から通した（2026-12-19）:

- 対話の `init`（何も外さない）→ `setup` → `doctor` → `check` 15/15。clone から 48 秒（ツールと pnpm のキャッシュあり）
- 初回の目安: 空のフォルダへの `mise install` が 35 秒、キャッシュなしの `setup` が 38 秒、`check` が 36 秒。合わせて約 2 分
- 空白と日本語を含むパスで `databricks,cdk,cfn` を外して `check` 11/11

Mac（Apple Silicon）の実機で、本人が「Use this template」で作ったリポジトリを clone し、`mise trust` → `mise install` → 対話の `init`（何も外さない）→ `setup` → `check` を通した（2026-12-19）: 15/15。シェルの時刻表示は最初から最後まで 23:48 で、全体で約 1 分（ツールのキャッシュあり）。
このとき uv が mise の Python（3.12.16）でなく 3.12.7 で `.venv` を作ったので、#19 で直した（uv を mise の Python に固定し、doctor がずれを検出する）。
同じ #19 で、Python のコードはビルドしない（`src/app` のまま）ことにしたため、init はフォルダと import を変えなくなった。
