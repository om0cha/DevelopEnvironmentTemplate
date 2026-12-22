---
status: accepted
date: 2026-12-18
deciders: [om0cha]
---

# 0015. 作業の流れはテンプレートで形を決め、pr-check と Stop フックで守らせる

## 背景と課題

AGENTS.md の「作業の流れ」（Issue → research → spec の承認 → plan / tasks → テスト駆動 → PR → 振り返り）は、
書いてあるだけでは守られません。人もエージェントも、形の決まった入口と、外れたときに機械が止める仕組みが要ります。
また、エージェントが検査の落ちたまま「終わりました」と止まることがあります。

## 判断の軸

- 入口（Issue と PR）の形をそろえ、抜けを機械で見つける
- エージェントには、検査が通るまで自分で直させる。ただし無限には回さず、決まった回数で人に渡す
- Dependabot など、人以外が作る PR を止めない

## 検討した選択肢

1. Issue フォーム・PR テンプレート・spec の雛形で形を決め、PR は `pr-check` で、エージェントの終わり方は Stop フックで守らせる
2. テンプレートだけ置き、守るかどうかはレビューに任せる
3. Stop フックで `mise run check`（全部）を回す

## 決定

選択肢 1 を採用する。

| 対象 | 仕組み |
| --- | --- |
| Issue | `.github/ISSUE_TEMPLATE/`（機能・不具合・小さな変更）。白紙の Issue は作れない。小さな変更は `no-spec` ラベルが付く |
| spec | `docs/specs/_template/` を複製する（`spec` スキル）。`spec.md` の「状態」が「承認済み」になるまで実装しない |
| PR | `.github/pull_request_template.md`（意図・変更・テスト・振り返り）。`pr-check` がタイトル（Conventional Commits）、節が埋まっていること、`Closes #<番号>` を確かめる。必須チェックにする |
| PR の例外 | Dependabot の PR はタイトルだけ見る。Issue のない小さな修正は `no-issue` ラベルで Issue の検査を外す |
| ラベル | `mise run github:settings -- --apply` が作る（feature / bug / chore / no-spec / no-issue） |
| エージェントの終わり方 | Claude Code の Stop フック `stop-check`。変更があるときだけ `check:fast` を回し、落ちていたら失敗と直し方を渡して続けさせる。3 回で通らなければ止めて人に渡す |

Stop フックの「3 回」は `check:fast` が落ちたまま止まろうとした回数で、AGENTS.md の「作業を止める条件」（同じ方針で 2 回失敗したら止まる。ガイドブック 1.7.6、ADR-0018）とは数えるものが違う。前者は検査を通すための機械の上限、後者は方針を見直すためのエージェントの判断で、両方を置く。

Stop フックで回すのは `check:fast` だけにする。`check`（CDK の synth を含む）は数十秒かかり、止まるたびに待たせるには重い。PR の前の `check` は AGENTS.md の約束と CI で守る。

### 結果

- 良い点: 形の抜け（Issue のない PR、空のテスト欄）が PR の段階で見つかる。エージェントが落ちた検査を残して止まらない
- 悪い点: PR の本文を直すたびに `pr-check` が走る。Stop フックは変更があるたびに数秒待たせる。
  Codex には同じ Stop フックを入れていない（Codex のフックの仕様が固まったら足す）
- 見直す条件: Stop フックの待ちが気になったとき。3 回で足りない、または多すぎると分かったとき（retro で回数を見直す）

## 参考（2026-12-18 確認）

- [Claude Code hooks（Stop の `decision: block`）](https://docs.claude.com/en/docs/claude-code/hooks)
- [GitHub の Issue フォーム](https://docs.github.com/en/communities/using-templates-to-encourage-useful-issues-and-pull-requests/syntax-for-issue-forms)
