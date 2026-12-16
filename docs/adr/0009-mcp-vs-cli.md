---
status: proposed
date: 2026-12-16
deciders: [om0cha]
---

# 0009. MCP と CLI の使い分け

## 背景と課題

エージェントが GitHub・AWS・Databricks を操作する手段として、CLI（`gh` / `aws` / `databricks` / `cdk`）と
MCP サーバーがあります。著名な実践者の間では CLI に寄せる流れがある一方、MCP は権限の整備や導入の手軽さで利点があります。
現時点では判断材料が足りないため、P4 で実測してから決めます。

## 判断の軸

- コンテキスト消費（MCP はツール定義が常時読み込まれる）
- 権限の絞りやすさと監査（例: AWS MCP Server は IAM で操作を制限でき CloudTrail に残る）
- 導入と利用のハードル
- Claude Code と Codex の両方で同じように使えること

## 検討した選択肢

1. CLI を既定にし、MCP は既定で無効の opt-in
2. MCP を既定で有効にし、CLI は補助
3. 用途ごとに使い分ける（例: 読み取りは CLI、本番に近い操作は権限を絞った MCP）

## 決定

未決定。P4 では MCP を定義だけ置き、有効・無効を切り替えられるようにした。

- Claude Code: `.mcp.json` に定義。プロジェクトの MCP は初回に人が承認するまで使われない
- Codex: `.codex/config.toml` に `enabled = false` で定義。使うときだけ有効にする
- 最初の定義は読み取り専用の AWS Knowledge MCP（AWS のドキュメント検索）だけ

次を、ハーネスにサインインした手元の環境で実測し、その結果でこの ADR を更新する
（測り方は `mise run skills:eval` と同じく、同じ依頼を CLI 版と MCP 版で解かせて比べる）。

- 各 MCP を有効にしたときのコンテキスト消費量
- 同じタスク（Issue の読み取り、CDK の差分確認など）を CLI と MCP で行ったときの成功率と所要時間
- 権限をどこまで絞れるか（IAM ロール、読み取り専用トークンなど）

## 参考（2026-12-16 確認）

- [Just Talk To It（Peter Steinberger）](https://steipete.me/posts/just-talk-to-it): GitHub MCP は約 23k トークン、`gh` は常時コストなし
- [Agentic Coding Recommendations（Armin Ronacher）](https://lucumr.pocoo.org/2025/6/12/agentic-coding.md): MCP は代替が不安定なときだけ使う
- [Agent Toolkit for AWS](https://aws.amazon.com/about-aws/whats-new/2026/05/agent-toolkit): AWS MCP Server の IAM ガードレールと CloudTrail 連携
