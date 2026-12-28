# 計画: ガイドブック準拠（#28）

## 方針

- 既存の仕組みに乗せる。新しいツールは `@vitest/coverage-v8`（vitest と同じ版）だけ
- Claude の Read の deny は手書きのまま（`agent_policy.py` が置き換えるのは `Bash(...)` だけ）。テストで必須の項目があるかを確かめる
- レビュー観点は `docs/review/viewpoints.md` の 1 ファイルにまとめ、reviewer と Codex のプロンプトはそこを指す。選ばなかった案: 観点をそれぞれのプロンプトに書く（二重管理になる）
- pr-check の AI 利用節は、既存の `SECTIONS` に足す（Dependabot はすでに除外されている）
- ライセンスは `deny-licenses` のまま。理由と移行先は ADR-0018
- カバレッジは `infra/cdk/lib/` だけを対象にし、`thresholds.perFile` で行 80%。`bin/app.ts` は synth の入口でテストしないので外す

## 変更するファイル

| ファイル | 変更 |
| --- | --- |
| `AGENTS.md` | 「作業を止める条件」節、trailer の約束 1 行 |
| `docs/adr/0015-*.md` | Stop フックの 3 回と停止条件の違い |
| `.claude/settings.json` | `disableBypassPermissionsMode`、Read の deny、`Read(./.env.example)` の allow |
| `.codex/config.toml` | `~/.aws`・`~/.ssh` の deny |
| `scripts/github_settings.py` | `code_scanning` 規則 |
| `.github/pull_request_template.md`, `scripts/pr_check.py` | AI 利用節 |
| `docs/review/viewpoints.md`（新規）, `.claude/agents/reviewer.md`, `.github/workflows/codex-review.yml` | レビュー観点 |
| `.github/workflows/dependency-review.yml` | 拒否一覧、PR への要約 |
| `infra/cdk/vitest.config.ts`, `infra/cdk/package.json` | カバレッジ |
| `docs/adr/0018-*.md`（新規） | ガイドブックとの対応と意図的な差 |
| `docs/getting-started.md` | 会話記録の保持日数 |
| `tests/test_guidebook_alignment.py`（新規）, `tests/test_pr_check.py` | テスト |

## 検証

- `mise run check:fast`（区切りごと）
- `mise run check`（PR の前）
- 手で: テストのない一時ファイルを `infra/cdk/lib/` に置くと vitest が落ちる（受け入れ条件 13）
- 人が: `github:settings -- --apply` を流す。Windows で `~/.aws` の Read が拒否されるか（受け入れ条件 16）

## リスクと戻し方

- `code_scanning` 規則で、CodeQL が動かない PR（Dependabot など）が詰まる → ruleset の規則を外して `--apply` し直す
- `disableBypassPermissionsMode` で、個人が承認なしモードを使えなくなる → 必要なら P7 の Dev Container で扱う
