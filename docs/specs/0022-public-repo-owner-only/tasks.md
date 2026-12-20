# テストリスト: Public リポジトリを変更できる人を持ち主と AI に絞る（#22）

- [x] 受け入れ条件 1, 2: Public のときだけ fork の PR の承認と interaction limits（`tests/test_agent_layer.py`）
- [x] 受け入れ条件 3: GITHUB_TOKEN の既定は読み取り（`tests/test_agent_layer.py`）
- [ ] 受け入れ条件 4: collaborator の一覧（持ち主が `mise run github:settings` で確かめる）
- [x] 受け入れ条件 5: claude.yml は COLLABORATOR で動かない（`tests/test_agent_layer.py`）
- [ ] 受け入れ条件 6: 外の人は Issue を開けない（任意。持ち主が別アカウントで）
- [ ] 受け入れ条件 7: 409 のとき止まらない（持ち主の単位の制限がある環境でだけ起きる）
