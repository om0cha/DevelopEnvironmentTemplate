---
status: accepted
date: 2026-12-18
deciders: [om0cha]
---

# 0014. 依存の更新は Dependabot、mise のツールは mise audit で見る

ADR-0013 の「依存の更新」の行（Renovate）を置き換えます。

## 背景と課題

ADR-0013 では版の更新に Renovate を選びました。ただし、利用先の会社のリポジトリ（GitHub Enterprise の organization）で使うには、次のどちらかが要ります。

- Mend の GitHub App を入れる（外部サービスにコードを読ませる申請が要る）
- Renovate を Actions で自分で動かす（組織内に GitHub App を作る申請と、リポジトリごとの opt-in が要る。個人の PAT は使わない）

求めることは、優先度の順に次の 2 つです。

1. 脆弱性を検知し、なるべく速く直す。特にデプロイされるライブラリ（Python と CDK の依存）
2. 古すぎる版を使い続けない。版の更新は月 1 回程度でよい

## 判断の軸

- 追加の申請や外部サービスなしで、テンプレートから作ったリポジトリですぐ動く
- 脆弱性の修正は定期実行を待たない
- Dependabot が見ない `mise.toml` のツールも、脆弱性だけは CI で止める

## 検討した選択肢

1. Dependabot（security updates と月 1 回の version updates）＋ `mise audit`
2. Renovate を Mend の GitHub App で使う
3. Renovate を Actions で動かす（組織内の GitHub App のトークン）

## 決定

選択肢 1 を採用する。

| 対象 | 仕組み |
| --- | --- |
| 依存の脆弱性（uv / pnpm / Actions） | Dependabot alerts と security updates。アラートが出た時点で個別に PR が来る。PR ごとの `dependency-review` は ADR-0013 のまま |
| 依存の版の更新 | `.github/dependabot.yml`。月 1 回（日本時間 9:00）、minor / patch は 1 本にまとめ、major は依存ごとに別の PR。公開から 7 日（major は 14 日）たった版だけ（`cooldown`。7 日は zizmor の推奨値。security updates には効かない） |
| mise のツールの脆弱性 | `mise audit`（OSV.dev を引く）を PR・main・毎月 1 日に実行する（`.github/workflows/mise-audit.yml`）。修正版がある脆弱性が見つかると失敗する（`scripts/tools_audit.py`）。修正版がないものは警告だけにし、全件を Security タブ（code scanning）に出す。`mise audit` 自体は修正版のない advisory でも失敗し、除外の仕組みもないため |
| mise のツールの古さ | 毎月 1 日に `mise outdated --bump` の結果を 1 つの Issue にまとめる（`scripts/tools_outdated.py`）。版は人か PR で上げる。python は 3.12 に留める（ADR-0003） |

`mise-audit` はルールセットの必須チェックにしない。OSV.dev が落ちると、関係のない PR まで止まるため。

### 結果

- 良い点: 申請も外部サービスも要らない。脆弱性の修正が速い。ツールの脆弱性も CI で止まる
- 悪い点: `mise.toml` のツールの版は自動では上がらない（Issue で知らせるだけ）。
  Dependabot の pnpm 対応は公式の対応表で v10 までと書かれている（lockfile の形式は同じ 9.0 で、alert は出ている）
- 見直す条件: Dependabot が pnpm 12 の lockfile を更新できないとき。会社で Renovate 用の GitHub App が使えるようになったとき

## 参考（2026-12-18 確認）

- [Dependabot options reference](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference)
- [Dependabot の対応エコシステム](https://docs.github.com/en/code-security/reference/supply-chain-security/supported-ecosystems-and-repositories)
- [mise audit](https://mise.jdx.dev/cli/audit.html)、[mise outdated](https://mise.jdx.dev/cli/outdated.html)
- [Mend Renovate Cloud の料金区分](https://docs.mend.io/renovate/latest/mend-renovate-cloud-resource-tiers)
