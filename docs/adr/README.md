# ADR（Architecture Decision Records）

後から覆しにくい判断を、そのときの背景と比較した選択肢ごと残します。
形式は [MADR](https://adr.github.io/madr/) を日本語にしたものです（[template.md](template.md)）。

## いつ書くか

- ツールやライブラリを選ぶ / やめるとき
- ディレクトリ構成、権限、データの流れなど、変えると多くのファイルに波及するもの
- エージェントの権限や MCP / CLI の扱いなど、安全性に関わるもの
- 迷って複数案を比べたとき（比べた結果を残す価値がある）

迷ったら書きます。書く手間より、後から理由が分からなくなる損失のほうが大きいからです。

## 書き方

1. `template.md` を `NNNN-<kebab-case-title>.md` としてコピーする（番号は連番）
2. `status: proposed` で PR を出し、マージ時に `accepted` にする
3. 判断を覆すときは古い ADR を消さず、`status: superseded by ADR-NNNN` にして新しい ADR を書く
4. 下の一覧に 1 行追加する

## 一覧

| 番号 | タイトル | 状態 |
| --- | --- | --- |
| [0001](0001-record-architecture-decisions.md) | 判断を ADR で記録する | accepted |
| [0002](0002-repository-layout.md) | リポジトリ構成と docs を記憶の正本にする | accepted |
| [0003](0003-toolchain-mise-uv-pnpm.md) | mise を唯一の入口にし、uv と pnpm を使う | accepted |
| [0004](0004-cdk-in-typescript.md) | CDK アプリは TypeScript で書く | accepted |
| [0005](0005-cross-platform-windows-native.md) | Windows はネイティブで対応し、補助スクリプトは Python で書く | accepted |
| [0006](0006-harness-agnostic-agent-layer.md) | エージェント設定は AGENTS.md と .agents/skills を正本にする | accepted |
| [0007](0007-github-issues-as-tickets.md) | チケットは GitHub Issues、中身はリポジトリのファイル | accepted |
| [0008](0008-distribution-template-repository.md) | Template repository で配布し、更新追従は Copier | accepted |
| [0009](0009-mcp-vs-cli.md) | MCP と CLI の使い分け | proposed |
| [0010](0010-env-vars-and-secrets.md) | 環境変数はリポジトリ内で定義し、認証情報はプロファイルに任せる | accepted |
| [0011](0011-quality-gates.md) | 品質ゲートは 1 つのランナーに集約し、mise run check から呼ぶ | accepted |
| [0012](0012-agent-layer.md) | エージェント層は「地図・仕組み・計測」の 3 つで組む | accepted |
| [0013](0013-ci-and-supply-chain-security.md) | CI は PR で 3 OS を回し、守りの本体は IAM と GitHub の設定に置く | accepted（依存の更新は 0014） |
| [0014](0014-dependency-updates-dependabot-and-mise-audit.md) | 依存の更新は Dependabot、mise のツールは mise audit で見る | accepted |
| [0015](0015-dev-flow-templates-and-loops.md) | 作業の流れはテンプレートで形を決め、pr-check と Stop フックで守らせる | accepted |
| [0016](0016-ci-agents-and-oidc-deploy.md) | CI のエージェントは呼ばれたときだけ動き、AWS へは OIDC のロールでだけ入る | accepted |
| [0017](0017-public-repo-owner-only-changes.md) | Public のまま、書き込める人を持ち主だけにし、外の人の入力を secret に届かせない | accepted |
| [0018](0018-ai-driven-development-guidebook.md) | デジタル庁の AI 駆動開発実践ガイドブックに合わせ、合わない点は理由を残す | accepted |
