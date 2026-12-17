# CLAUDE.md

@AGENTS.md

## Claude Code 固有の差分

規約の正本は上の AGENTS.md です。ここには Claude Code だけに関係することを書きます（ADR-0006）。

- スキルは `.agents/skills/` を編集し、`mise run agents:sync` で `.claude/skills/` へ同期する
- `.claude/settings.json` の permissions と hooks がチームの共通設定。個人の上書きは `.claude/settings.local.json`（git 管理外）
- セッション開始時に hook がブランチ・未コミットの変更・進行中の exec-plan を表示する。まずそれを読む
- 止まろうとすると Stop フックが `check:fast` を回す。落ちていたら失敗が渡されるので直す（3 回で通らなければ人に渡る。ADR-0015）
- PR を出す前のレビューは `reviewer` サブエージェント（`.claude/agents/reviewer.md`）に頼める
- MCP サーバーは `.mcp.json` に定義している。使うかどうかは初回にプロジェクトごとに承認する（ADR-0009）
