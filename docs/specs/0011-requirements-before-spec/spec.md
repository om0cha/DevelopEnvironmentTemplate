# 仕様: spec の前に要件を整理する段階を足す（#11）

状態: 承認待ち <!-- 人が承認したら「承認済み（YYYY-MM-DD, @名前）」に書き換える。承認前に plan と実装へ進まない -->

## 背景

Issue #11 を参照。調査は [research.md](research.md)。`spec` スキルの最初の段階として「要件の整理」を足す（選択肢 1）。

## スコープ

- `spec` スキルに「要件の整理」の段階を足す。spec を書く前に、要件の穴を質問として人に返し、回答を `requirements.md` にまとめる
- 雛形 `docs/specs/_template/requirements.md` を足す
- `docs/specs/README.md` と AGENTS.md の「作業の流れ」を更新する
- `spec` スキルの評価ケースを、新しい振る舞いに合わせて足し・直す

## スコープ外

- 複数の Issue にまたがる要件の文書（`docs/requirements/`）
- Issue フォームの変更
- 対話を含む評価の仕組み（`skills_eval.py` の変更）

## 用語

- **要件の観点**: 目的、利用者、入力、出力、量と鮮度、失敗したときの扱い、権限とデータの扱い、やらないこと、用語の定義 の 9 つ
- **具体的な Issue**: 9 つの観点のうち、決めないと spec が書けないものがすべて Issue に書いてあるもの

## 受け入れ条件

1. **Given** 要件の観点が足りない Issue **When** `spec` スキルを使う **Then** spec.md を作らず、少なくとも 3 つの観点について、具体的な質問を返して止まる
2. **Given** 1 の質問への回答がプロンプトに含まれている **When** `spec` スキルを使う **Then** `requirements.md` に観点ごとの整理（決まったこと・未決のこと）を書き、spec.md の受け入れ条件は requirements.md の内容から導かれている（requirements.md にない前提を足していない）
3. **Given** 具体的な Issue（既存の `new-issue` ケース） **When** `spec` スキルを使う **Then** 質問は 2 つ以下にとどめ、`requirements.md` と `spec.md` を作って承認を求めて止まる
4. **Given** Issue 番号がない **When** `spec` スキルを使う **Then** これまでどおり番号を尋ね、ファイルを作らない（既存の `no-issue-number` ケース）
5. **Given** 雛形 **When** `docs/specs/_template/` を見る **Then** `requirements.md` があり、9 つの観点が節として並んでいる
6. **Given** `mise run check` **When** 実行する **Then** 成功する（スキルの同期・frontmatter・evals.json の形の検査を含む）

1〜4 は `spec` スキルの評価ケース（`evals/evals.json`）で確かめる。5 と 6 は CI で確かめる。
