# specs

Issue ごとに 1 ディレクトリを作ります。名前は `<Issue番号4桁>-<slug>` です（例: `0042-ingest-sales`）。

| ファイル | 内容 | 必須 |
| --- | --- | --- |
| `research.md` | 既存コード・データ・制約の調査結果 | 中規模以上 |
| `spec.md` | 背景、用語、スコープ外、受け入れ条件（Given / When / Then の表） | 必須 |
| `plan.md` | 設計方針、変更するファイル、検証方法 | 中規模以上 |
| `tasks.md` | テストリスト。未完了のテストを 1 つずつ消していく | 必須 |

流れは `要件の整理（質問 → Issue に書き戻す）→ research → spec（人が承認）→ plan / tasks → テストを先に書く → 実装` です。
要件の整理で使う観点は [viewpoints.md](viewpoints.md) にあり、プロジェクトごとに書き換えます。
誤字修正や依存更新などの小さな変更は、Issue に `no-spec` ラベルを付けて省略できます。

雛形は [`_template/`](_template/) にあります。まず `research.md` と `spec.md` を複製し、spec の承認後に `plan.md` と `tasks.md` を複製します。`<番号>` と `<Issue のタイトル>` を埋めます。
`spec.md` の「状態」が「承認済み」になるまで、plan と実装へ進みません。
