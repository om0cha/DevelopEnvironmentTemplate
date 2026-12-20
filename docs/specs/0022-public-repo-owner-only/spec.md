# 仕様: Public リポジトリを変更できる人を持ち主と AI に絞る（#22）

状態: 承認待ち <!-- 人が承認したら「承認済み（YYYY-MM-DD, @名前）」に書き換える。承認前に plan と実装へ進まない -->

## 背景

Issue #22 を参照。

## 用語

| 用語 | 意味 |
| --- | --- |
| 持ち主 | リポジトリを持つアカウント（ここでは @om0cha）。GitHub の `author_association` では `OWNER` |
| collaborator | 持ち主が書き込み権限を渡した人。`COLLABORATOR` |
| 外の人 | 書き込み権限のない人。fork して PR を出したり、Issue やコメントを書いたりはできる |
| AI（代理） | 持ち主の認証で動く Claude Code / Codex と、持ち主が `@claude` で呼ぶ GitHub Actions |
| interaction limits | 一定期間、書き込み権限のない人の Issue・PR・コメントを止める GitHub の機能（最長 6 か月） |

## スコープ

- `github:settings` に、GITHUB_TOKEN の既定を読み取りにする設定、外の人の PR のワークフローを毎回承認待ちにする設定、interaction limits（collaborators_only、6 か月）を足す
- `github:settings` が、持ち主のほかに書き込める collaborator・招待・deploy key を表示する（消すのは人）
- `claude.yml` を呼べるのを持ち主と組織のメンバーだけにする

## スコープ外

- Private にすること（Free プランではルールセットが効かなくなり、会社のアカウントから Template として使えなくなる）
- fork を禁止すること（個人の Public リポジトリでは止められない。fork は元のリポジトリを変えない）
- Codex（`codex-review.yml` と手元の CLI）の変更。`codex-review.yml` は同じリポジトリのブランチからの PR でだけ動き（ブランチを作れるのは書き込める人だけ）、fork の PR に secret を渡さない。CLI は持ち主の認証で動く
- interaction limits の期限切れを自動でかけ直すこと（持ち主の管理者権限のトークンを CI に置くことになるため）

## 受け入れ条件

| # | Given（前提） | When（操作） | Then（結果） | 確かめ方 |
| --- | --- | --- | --- | --- |
| 1 | Public のリポジトリ | `mise run github:settings` | fork の PR の承認と interaction limits が表示される | pytest |
| 2 | Private のリポジトリ | `mise run github:settings` | 上の 2 つは表示されず、適用もされない | pytest |
| 3 | どちらでも | `mise run github:settings` | GITHUB_TOKEN の既定が読み取り、Actions に PR を承認させない、と表示される | pytest |
| 4 | 持ち主のほかに collaborator がいる | `mise run github:settings` | その人の名前と権限が表示される | 手で確かめる |
| 5 | collaborator が `@claude` を書く | Issue にコメントする | claude.yml のジョブが動かない | pytest（if の条件） |
| 6 | 持ち主が適用した | 外の人のアカウントで Issue を開こうとする | 開けない | 手で確かめる（任意） |
| 7 | 持ち主の単位で interaction limits がある | `--apply` | 失敗で止まらず、理由を表示して続ける | 手で確かめる |
