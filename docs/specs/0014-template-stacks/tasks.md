# テストリスト: P6 後半 CDK と CloudFormation を外す、getting-started、Template 設定（#14）

- [ ] 受け入れ条件 1: `--remove cdk` の結果（`tests/test_init.py` の複製テスト、CI）
- [ ] 受け入れ条件 2: `--remove cfn` の結果（同）
- [ ] 受け入れ条件 3: `--remove cdk,cfn` の結果（同）
- [ ] 受け入れ条件 4: `infra/cfn/` に cfn-lint がかかる（`mise run check`）
- [ ] 受け入れ条件 5: 複数スタックの印は、すべて外したときだけ消える（`tests/test_init.py`）
- [ ] 受け入れ条件 6: `stacks.toml` の不正なパスで、何も書かずに失敗する（`tests/test_init.py`）
- [ ] 受け入れ条件 7: 何も外さなくても `template` の印は消える（`tests/test_init.py`）
- [ ] 受け入れ条件 8: `github:settings` の表示に `is_template` がある / init 後はない（`tests/test_init.py`）
- [ ] 受け入れ条件 9: CI の外し方 4 通りが必須チェック
- [ ] 受け入れ条件 10: 本人が Windows と Mac で 10 分以内（手で確かめる）
- [ ] 受け入れ条件 11: init しない状態で `mise run check`
- [ ] 追加: 1 行の印 `stack-line:` で、その行だけ消える（`tests/test_init.py`）
- [ ] 追加: `--remove template` は失敗する（`tests/test_init.py`）
