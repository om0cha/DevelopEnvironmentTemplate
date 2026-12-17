---
status: accepted
date: 2026-12-17
deciders: [om0cha]
---

# 0013. CI は PR で 3 OS を回し、守りの本体は IAM と GitHub の設定に置く

## 背景と課題

P1〜P4 では、macOS のホストランナーが起動しないことがあるため、CI を main への push と手動実行だけにしていました。
これではマージした後でしか問題に気づけません。あわせて、依存とワークフローの供給網の守りと、
エージェントに実行させないコマンドの管理（Claude Code と Codex で同じにする）を決める必要があります。

## 判断の軸

- 問題を PR の段階で見つける。ただしランナー不足で PR が止まらない
- 守りは「止めやすい場所」に置く。コマンドの型より IAM、手作業より設定とコード
- Claude Code と Codex で、止めるコマンドが同じであること

## 検討した選択肢

1. PR で 3 OS を回し、ルールセットで必須にするのは ubuntu と windows だけ。macOS は結果を見るが必須にしない
2. PR では ubuntu と windows だけを回し、macOS は main と定期実行で回す
3. CI は main だけ（P1〜P4 の形）

## 決定

選択肢 1 を採用する。

| 対象 | 仕組み |
| --- | --- |
| CI | `bootstrap.yml` を PR・main・手動で 3 OS 実行。必須チェックは `scripts/github_settings.py` のルールセットで定義 |
| Actions | commit SHA で固定（タグはコメント）、`permissions: contents: read`、`persist-credentials: false`。`zizmor --offline` を `mise run check` に入れる |
| 依存の更新 | **ADR-0014 で Dependabot に置き換え。** 当初は Renovate（`renovate.json`）。公開から 1 日以上の版だけ、minor / patch はまとめ、major は Dependency Dashboard で承認してから。Python は 3.12 に留める |
| 依存の脆弱性 | Dependabot alerts / security updates、PR ごとの `dependency-review`（high 以上で失敗） |
| コードの脆弱性 | CodeQL（python / javascript-typescript / actions）を PR・main・週 1 回 |
| 秘密情報 | secret scanning と push protection（コミット前の gitleaks は ADR-0011） |
| リポジトリ設定 | `mise run github:settings -- --apply` を人が実行する（squash のみ、ブランチ自動削除、main のルールセット、上の機能の有効化）。エージェントには実行させない |
| エージェントのコマンド | 正本 `.agents/policy.toml` を `mise run agents:sync` が Claude の `permissions.deny` と Codex の `.codex/rules/default.rules` へ書き出し、`check` が一致と `codex execpolicy check` の結果を確かめる |
| Codex の権限 | `default_permissions` のプロファイル（作業ツリーに書き込み可、`.env` などは deny、通信なし）。`sandbox_mode` とは併用しない |
| AWS | エージェント用の `AWS_PROFILE` は ReadOnly の権限セットか dev アカウントに限る。デプロイは CI の OIDC ロールだけ（P5-2）。`mise run doctor` が広い権限のロールを警告する |

### 結果

- 良い点: 問題が PR で見つかる。macOS が起動しなくてもマージは止まらない。止めるコマンドの一覧が 1 か所になった
- 悪い点: macOS 固有の失敗は「必須でない赤」として見落としうる。リポジトリ設定は人の操作が 1 回要る。
  Renovate は GitHub App のインストールが要る（ADR-0014 で Dependabot に変更）
- 見直す条件: macOS のランナーが安定したら必須チェックに加える。ハーネスが共通の権限設定を持ったら policy.toml の書き出しをやめる

## 参考（2026-12-17 確認）

- [zizmor](https://docs.zizmor.sh/)、[Renovate の minimumReleaseAge](https://docs.renovatebot.com/configuration-options/#minimumreleaseage)
- [Codex Rules](https://learn.chatgpt.com/docs/agent-configuration/rules.md)、[Codex Permissions](https://learn.chatgpt.com/codex/permissions.md)
- [GitHub rulesets の API](https://docs.github.com/en/rest/repos/rules)
