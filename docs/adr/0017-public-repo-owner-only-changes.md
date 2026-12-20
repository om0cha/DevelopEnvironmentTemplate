---
status: accepted
date: 2026-12-20
deciders: [om0cha]
---

# 0017. Public のまま、書き込める人を持ち主だけにし、外の人の入力を secret に届かせない

## 背景と課題

このリポジトリは Public の Template。持ち主は「変更は自分か、自分の代理の AI だけ」にしたい（#22）。
GitHub では Public でも push・マージ・設定の変更は書き込み権限のある人に限られる。外の人に残るのは、fork の PR でワークフローを動かすことと、Issue・コメントの文章を `@claude` のエージェントに読ませること。

## 判断の軸

- 変更できる人を、設定で確かめられる形で持ち主だけにする
- secret（Anthropic の認証、AWS の OIDC）を持つ仕組みに、外の人の入力を届かせない
- Template として配れること、1 人で回せること

## 検討した選択肢

1. Private にする
2. Public のまま GitHub の設定と workflow の条件で絞る
3. 2 に加えて CODEOWNERS のレビューを必須にする

## 決定

選択肢 2 を採用する。理由: Free プランではルールセットが Public でしか効かず、Private にすると main の保護がなくなる。Template として会社のアカウントから使うにも Public が要る。

- 書き込める人: 持ち主だけ。`github:settings` が collaborator・招待・deploy key を表示する
- ワークフロー: GITHUB_TOKEN の既定は読み取り、Actions は PR を承認できない。外の人の PR は毎回、持ち主が承認するまで動かない
- 入力: interaction limits（collaborators_only）で外の人の Issue・PR・コメントを止める。`claude.yml` は OWNER と MEMBER だけが呼べる
- AI は持ち主の認証（cloud セッションの push、GitHub App）で動くので、ルールセットの PR 必須とチェックをそのまま通る。bypass は誰にも渡さない

### 結果

- 良い点: 外の人は読む・fork するだけになる。secret を持つジョブは持ち主の操作でしか動かない
- 悪い点 / 受け入れるコスト: interaction limits は最長 6 か月で切れ、かけ直しは手作業（`github:settings -- --apply`）。外の人からの Issue や PR（善意の報告も）を受けられない。脆弱性は Private vulnerability reporting で受ける
- 見直す条件: 他の人と共同で開発するとき（collaborator を足し、claude.yml に COLLABORATOR を戻す）。GitHub が恒久の制限を出したとき

## 選択肢の比較

### 選択肢 1: Private

- 良い: 外の人は読むこともできない
- 悪い: Free ではルールセット・CodeQL・secret scanning の一部が止まる。Template として会社から使えない

### 選択肢 2: Public のまま絞る

- 良い: 保護と配布を両立できる
- 悪い: 期限つきの設定を人がかけ直す

### 選択肢 3: CODEOWNERS のレビュー必須

- 良い: main への変更に持ち主の承認を必ず挟める
- 悪い: PR は持ち主の名前で出るので自分では承認できず、1 人では詰まる。書き込める人が持ち主だけなら得るものがない

## 参考

- REST API: Actions の権限（fork-pr-contributor-approval、workflow）<https://docs.github.com/en/rest/actions/permissions>（2026-12-20 確認）
- REST API: interaction limits <https://docs.github.com/en/rest/interactions/repos>（2026-12-20 確認）
- Limiting interactions in your repository <https://docs.github.com/en/communities/moderating-comments-and-conversations/limiting-interactions-in-your-repository>（2026-12-20 確認）
