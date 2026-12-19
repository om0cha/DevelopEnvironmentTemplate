# docs

このリポジトリの「記憶」です。エージェントはセッションをまたいで覚えていないため、
仕様・計画・進捗・判断理由はすべてここに置き、git で管理します。

| ディレクトリ | 置くもの | 書くタイミング |
| --- | --- | --- |
| [specs/](specs/README.md) | Issue ごとの調査・仕様・設計・テストリスト | Issue に着手するとき |
| [exec-plans/](exec-plans/README.md) | 複数セッションにまたがる作業の実行計画と進捗ログ | 大きい作業を始めるとき |
| [adr/](adr/README.md) | 後から覆しにくい判断の記録 | そういう判断をしたとき |
| [references/](references/README.md) | エージェント向けの参考資料（ツールの llms.txt など） | 外部仕様を参照させたいとき |
| [getting-started.md](getting-started.md) | テンプレートから新しいリポジトリを作る手順 | init や setup の手順を変えたとき |

## 置き場所の決め方

- 「なぜ・何を」作るか → GitHub Issue（チケットの正本）
- 「どう作るか・どこまでできたか」 → `specs/` と `exec-plans/`（中身の正本）
- 「なぜそう決めたか」 → `adr/`

GitHub Issue とファイルは Issue 番号で結び付けます（例: `specs/0042-ingest-sales/`）。
同じ内容を両方に書かないでください。
