# テストリスト: spec の前に要件を整理する段階を足す（#11）

<!-- spec.md の受け入れ条件の順。スキルのテストは評価ケース（.agents/skills/spec/evals/evals.json）で書く -->

- [ ] 受け入れ条件 1: 観点の足りない Issue では spec を作らずに 3 つ以上の観点で質問する（eval `vague-issue-asks`）
- [ ] 受け入れ条件 2: 回答があれば Issue に「要件の整理」節を書き足し、spec はその節から導く（eval `answers-to-issue-and-spec`）
- [ ] 受け入れ条件 3: 具体的な Issue では質問 2 つ以下で spec まで進む（eval `new-issue` を更新）
- [ ] 受け入れ条件 4: viewpoints.md に足した観点も質問する（eval `custom-viewpoint`）
- [ ] 受け入れ条件 5: Issue 番号がなければ聞き返す（eval `no-issue-number`、既存）
- [x] 受け入れ条件 6: viewpoints.md と Issue フォームの説明（`mise run check` の markdownlint / yamllint、目視）
- [x] 受け入れ条件 7: `mise run check` が通る

1〜5 は評価ケースを書き、スキルを実装済み。`mise run skills:eval -- spec` は人の手元で実行し、結果をこの PR に書く（クラウドの環境では Claude にサインインできない）。
