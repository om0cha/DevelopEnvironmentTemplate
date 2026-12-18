# 計画: spec の前に要件を整理する段階を足す（#11）

## 方針

- `spec` スキルの手順の最初に「要件の整理」を足す。新しいスキルは作らない（research.md の選択肢 1）
- 観点の一覧は `docs/specs/viewpoints.md`（プロジェクトが編集する）。スキルには観点を書かず、この一覧を読ませる
- 質問への回答は Issue 本文の「要件の整理」節に書き戻す（`gh issue edit <番号> --body-file`）。
  `gh` が使えないときは、書き足す節の本文を人に渡して貼ってもらう
- 具体的な Issue では質問を 2 つ以下にする。決めないと spec が書けない観点だけを聞く（全観点を毎回聞かない）

選ばなかった案: 観点をスキル本文に書く（プロジェクトごとに変えるとスキルの評価がずれる）、
`requirements.md` に回答を残す（Issue と同じ内容を 2 か所に書くことになる）。

## 変更するファイル

| ファイル | 変更 |
| --- | --- |
| `.agents/skills/spec/evals/evals.json` | 受け入れ条件 1〜5 のケース（先に書く） |
| `docs/specs/viewpoints.md` | 新規。観点・聞くこと・例 |
| `.agents/skills/spec/SKILL.md` | 手順 0「要件の整理」、守ること |
| `.claude/skills/spec/SKILL.md` | `mise run agents:sync` で生成 |
| `.github/ISSUE_TEMPLATE/feature.yml` | 「要件の整理」節が後から足されることの説明 |
| `docs/specs/README.md`、AGENTS.md | 流れに 1 段階を足す |

## 検証

- `mise run check`（同期・frontmatter・evals.json の形、markdownlint、yamllint）
- `mise run skills:eval -- spec`（人の手元。この環境では Claude にサインインできない）

## リスクと戻し方

- 質問が多すぎて手間になる → 評価ケース 3（具体的な Issue では 2 つ以下）で見張る。多いと分かったら viewpoints.md の「聞くこと」を絞る
- 戻すときは、この PR を revert する（スキルと雛形だけの変更）
