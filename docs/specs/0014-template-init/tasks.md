# テストリスト: P6 テンプレートとして配布できるようにする（#14）

- [ ] 受け入れ条件 1: 名前・パッケージの置き換えと、印の間の削除（`tests/test_init.py`）
- [ ] 受け入れ条件 2: 複製したリポジトリで init 後、`.claude/settings.json` と `.codex/rules/` に databricks がない（`tests/test_init.py`）
- [ ] 受け入れ条件 3: init 後の `mise.toml` に databricks-cli と DATABRICKS_CONFIG_PROFILE がない（`tests/test_init.py`）、doctor は CI のジョブで確かめる
- [ ] 受け入れ条件 4: CI の init ジョブで `mise run check` が通る
- [ ] 受け入れ条件 5: `--name --remove --yes` で input を呼ばない（`tests/test_init.py`）
- [ ] 受け入れ条件 6: 閉じていない印で、どのファイルも変えずに失敗し、ファイル名と行番号を出す（`tests/test_init.py`）
- [ ] 受け入れ条件 7: 知らないスタック名で、外せる一覧を出して失敗する（`tests/test_init.py`）
- [ ] 受け入れ条件 8: bootstrap に init ジョブがあり、必須チェックに入っている
- [ ] 受け入れ条件 9: init を実行しない状態で `mise run check` が通る
- [ ] 追加: 未コミットの変更があると止まる（`tests/test_init.py`）
