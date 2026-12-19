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
- [ ] 受け入れ条件 10: 本人が Windows と Mac で 10 分以内（手で確かめる）
- [x] 受け入れ条件 11: init しない状態で `mise run check`
- [x] 追加: 1 行の印 `stack-line:` で、その行だけ消える（`tests/test_init.py`）
- [x] 追加: `--remove template` は失敗する（`tests/test_init.py`）
- [x] 追加: 消した跡に空行が重ならない（`tests/test_init.py`。外したあとの taplo・yamllint・markdownlint が落ちたため）
- [x] 追加: 外したあとの YAML が yamllint を通る（`tests/test_init.py` の複製テスト）

手元の `git clone` で外し方 4 通りそれぞれ init → `check` を通した（2026-12-19）:
`databricks` 15/15、`cdk` 12/12、`cfn` 15/15、`databricks,cdk,cfn` 11/11（外したスタックの検査は数に入らない）。
