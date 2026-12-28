# テストリスト: ガイドブック準拠（#28）

- [x] 受け入れ条件 1: AGENTS.md に停止条件の 4 項目があり 110 行以下（`tests/test_guidebook_alignment.py`）
- [x] 受け入れ条件 2: disableBypassPermissionsMode が disable（`tests/test_guidebook_alignment.py`）
- [x] 受け入れ条件 3: Read の deny に .env の代表名・secrets・~/.aws・~/.ssh（`tests/test_guidebook_alignment.py`）
- [x] 受け入れ条件 4: .env.example に当たる Read の deny がない（`tests/test_guidebook_alignment.py`）
- [x] 受け入れ条件 5: Codex の filesystem で ~/.aws と ~/.ssh が deny（`tests/test_guidebook_alignment.py`）
- [x] 受け入れ条件 6: ruleset に CodeQL の code_scanning 規則（`tests/test_guidebook_alignment.py`）
- [x] 受け入れ条件 7: AI 利用節がない・空なら pr-check が落ちる（`tests/test_pr_check.py`）
- [x] 受け入れ条件 8: AI 利用節が埋まっていれば何も言わない（`tests/test_pr_check.py`）
- [x] 受け入れ条件 9: Dependabot には AI 利用節を求めない（`tests/test_pr_check.py`）
- [x] 受け入れ条件 10: レビュー観点ファイルに 3 つの表と「該当しない観点は書かない」（`tests/test_guidebook_alignment.py`）
- [x] 受け入れ条件 11: reviewer と codex-review が観点ファイルを指す（`tests/test_guidebook_alignment.py`）
- [x] 受け入れ条件 12: dependency-review の拒否一覧・要約・権限（`tests/test_guidebook_alignment.py`）
- [x] 受け入れ条件 13: テストのない lib のファイルで vitest が落ちる（手で: 一時ファイルで `Coverage for lines (0%) does not meet ... threshold (80%)` を確認、2026-12-22）
- [x] 受け入れ条件 14: mise run check が通る（CI。手元では gitleaks 以外の 14 件が通過）
- [x] 受け入れ条件 15・17: ADR-0018（目視）
- [x] 受け入れ条件 16: Windows で ~/.aws の Read が拒否される（人が実機で確認、2026-12-26, @om0cha）
- [x] 受け入れ条件 18: guard-secrets が Bash の ~/.aws・~/.ssh を止め、aws コマンドは止めない（`tests/test_agent_layer.py`）
