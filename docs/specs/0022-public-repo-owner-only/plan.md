# 計画: Public リポジトリを変更できる人を持ち主と AI に絞る（#22）

## 方針

GitHub の権限モデルでは、変更（push・マージ・設定）はもともと書き込み権限のある人だけ。
そこで「書き込める人を増やさない（一覧で見る）」と「外の人の入力を、secret を持つ仕組みに届かせない」の 2 つに絞る。判断は ADR-0017。

- 選ばなかった案: Private にする（ルールセットが止まり、Template として配れない）
- 選ばなかった案: CODEOWNERS のレビュー必須（持ち主が自分の PR を承認できないので詰まる。AI の PR も持ち主の名前で出る）
- 選ばなかった案: interaction limits を CI で毎月かけ直す（管理者権限のトークンを secret に置くほうが危ない）

## 変更するファイル

| ファイル | 変更 |
| --- | --- |
| `scripts/github_settings.py` | Actions の権限、fork の PR の承認、interaction limits、書き込める人の一覧 |
| `.github/workflows/claude.yml` | COLLABORATOR を外す |
| `tests/test_agent_layer.py` | 受け入れ条件 1〜3, 5 |
| `docs/adr/0017-*.md`, `SECURITY.md`, `docs/getting-started.md` | 判断と運用（6 か月ごとのかけ直し） |

## 検証

- `mise run check:fast`（区切りごと）
- `mise run check`（PR の前）
- 持ち主が `mise run github:settings` で一覧を見てから `-- --apply`

## リスクと戻し方

- interaction limits が Dependabot や `claude[bot]` を止めたら: Settings → Moderation options → Interaction limits で外し、この設定を外す PR を出す
- 戻すときは Settings の画面で各項目を元に戻す（スクリプトは既定に戻す処理を持たない）
