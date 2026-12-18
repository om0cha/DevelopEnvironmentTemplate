# テストリスト: P6 テンプレートとして配布できるようにする（#14）

- [x] 受け入れ条件 1: 名前・パッケージの置き換えと、印の間の削除（`tests/test_init.py`）
- [x] 受け入れ条件 2: 複製したリポジトリで init 後、`.claude/settings.json` と `.codex/rules/` に databricks がない（`tests/test_init.py`）
- [x] 受け入れ条件 3: init 後の `mise.toml` に databricks-cli と DATABRICKS_CONFIG_PROFILE がない（`tests/test_init.py`）、doctor は CI のジョブで確かめる
- [ ] 受け入れ条件 4: CI の init ジョブで `mise run check` が通る
- [x] 受け入れ条件 5: `--name --remove --yes` で input を呼ばない（`tests/test_init.py`）
- [x] 受け入れ条件 6: 閉じていない印で、どのファイルも変えずに失敗し、ファイル名と行番号を出す（`tests/test_init.py`）
- [x] 受け入れ条件 7: 知らないスタック名で、外せる一覧を出して失敗する（`tests/test_init.py`）
- [x] 受け入れ条件 8: bootstrap に init ジョブがあり、必須チェックに入っている（`scripts/github_settings.py`。ルールセットへの反映は人が `github:settings -- --apply`）
- [x] 受け入れ条件 9: init を実行しない状態で `mise run check` が通る
- [x] 追加: 未コミットの変更があると止まる（`tests/test_init.py`）
- [x] 追加: 外したあとの Python が ruff の整形と lint を通る（`tests/test_init.py`。doctor の空行の残りで一度落ちた）

手元の複製（`git clone` → init → `check`）で 15 検査すべて成功し、doctor は Databricks を検査しなかった（2026-12-19）。
