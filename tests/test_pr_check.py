"""scripts/pr_check.py の、PR のタイトルと本文の検査のテスト。"""

from __future__ import annotations

import pr_check as t

GOOD = """<!-- テンプレートの説明 -->
## 意図

売上の取り込みを日次にする。

Closes #42

## 変更

- 取り込みジョブを追加

## テスト

- `mise run check`

## 振り返り

- なし

## AI 利用

- ツールとモデル: Claude Code / claude-opus-5-5
- 渡した情報の区分: 公開情報のみ
- 人が確かめたこと: 差分を読んだ
"""


def test_good_pr_passes() -> None:
    assert t.problems("feat(ingest): 日次で取り込む", GOOD, "om0cha", []) == []


def test_title_must_be_conventional() -> None:
    found = t.problems("日次で取り込む", GOOD, "om0cha", [])
    assert len(found) == 1 and "Conventional Commits" in found[0]
    assert t.problems("fix!: 互換のない修正", GOOD, "om0cha", []) == []


def test_empty_template_sections_and_issue_are_reported() -> None:
    template = "## 意図\n\n<!-- 書く -->\n\nCloses #\n\n## 変更\n\n-\n\n## テスト\n\n-\n"
    found = t.problems("docs: 説明を直す", template, "om0cha", [])
    assert any("`## 意図` が空" in p for p in found)
    assert any("`## 変更` が空" in p for p in found)
    assert any("`## 振り返り` の節がない" in p for p in found)
    assert any("Issue につながっていない" in p for p in found)


def test_no_issue_label_and_bots() -> None:
    body = GOOD.replace("Closes #42", "")
    assert any("Issue" in p for p in t.problems("docs: 誤字", body, "om0cha", []))
    assert t.problems("docs: 誤字", body, "om0cha", ["no-issue"]) == []
    assert t.problems("build(deps): bump x", "Bumps x.", "dependabot[bot]", []) == []


def test_issue_link_inside_comment_does_not_count() -> None:
    body = GOOD.replace("Closes #42", "<!-- Closes #42 -->")
    assert any("Issue" in p for p in t.problems("feat: x", body, "om0cha", []))


def test_main_reads_env() -> None:
    env = {"PR_TITLE": "feat: x", "PR_BODY": GOOD, "PR_AUTHOR": "om0cha", "PR_LABELS": ""}
    assert t.main(env) == 0
    assert t.main({**env, "PR_TITLE": "x"}) == 1


def test_ai_usage_section_is_required() -> None:
    missing = GOOD.split("## AI 利用", 1)[0]
    found = t.problems("feat: x", missing, "om0cha", [])
    assert any("`## AI 利用` の節がない" in p for p in found)
    empty = missing + "## AI 利用\n\n<!-- 書く -->\n\n-\n"
    found = t.problems("feat: x", empty, "om0cha", [])
    assert any("`## AI 利用` が空" in p for p in found)


def test_dependabot_needs_no_ai_usage_section() -> None:
    assert t.problems("build(deps): bump x", "Bumps x.", "dependabot[bot]", []) == []
