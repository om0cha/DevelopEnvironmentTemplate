"""PR のタイトルと本文が約束の形になっているかを確かめる（.github/workflows/pr-check.yml から呼ぶ）。

- タイトル: Conventional Commits（squash したときのコミットメッセージになる）
- 本文: PR テンプレートの節（意図・変更・テスト・振り返り・AI 利用）が埋まっている。
  AI 利用はガイドブック 1.4.3 の記録（ツールとモデル、渡した情報の区分、人が確かめたこと。ADR-0018）
- Issue: `Closes #<番号>` などで Issue につながっている（AGENTS.md「Issue 番号のない作業は始めない」）

Dependabot の PR は本文の形が決まっているので、タイトルだけを見る。
誤字修正など Issue のない PR は `no-issue` ラベルで Issue の検査を外せる。

入力は環境変数で受け取る（ワークフローの式を run: に埋め込まないため）:
    PR_TITLE, PR_BODY, PR_AUTHOR, PR_LABELS（カンマ区切り）
"""

from __future__ import annotations

import io
import os
import re
import sys
from collections.abc import Mapping, Sequence

TYPES = (
    "feat",
    "fix",
    "docs",
    "style",
    "refactor",
    "perf",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
)
TITLE = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([\w./-]+\))?!?: \S.*$")
SECTIONS = ("意図", "変更", "テスト", "振り返り", "AI 利用")
ISSUE_LINK = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|refs?)\s+#\d+", re.IGNORECASE)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
BOTS = ("dependabot[bot]",)
NO_ISSUE_LABEL = "no-issue"


def sections(body: str) -> dict[str, str]:
    """`## 見出し` ごとの中身（HTML コメントを除く）。"""
    result: dict[str, str] = {}
    current: str | None = None
    for line in COMMENT.sub("", body).splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            current = str(heading.group(1))
            result[current] = ""
        elif current is not None:
            result[current] += line + "\n"
    return result


def filled(text: str) -> bool:
    """箇条書きの記号や空の `Closes #` だけでなく、中身があるか。"""
    stripped = re.sub(r"(?m)^\s*(?:[-*]|\d+\.)\s*$", "", text)
    stripped = re.sub(r"(?im)^\s*closes\s+#\s*$", "", stripped)
    return bool(stripped.strip())


def problems(title: str, body: str, author: str, labels: Sequence[str]) -> list[str]:
    found: list[str] = []
    if not TITLE.match(title):
        found.append(
            f"タイトルが Conventional Commits ではない: {title!r}\n"
            f"    直し方: `<type>(<scope>): <要約>` にする。type は {', '.join(TYPES)}"
        )
    if author in BOTS:
        return found
    parts = sections(body)
    for name in SECTIONS:
        if name not in parts:
            found.append(
                f"本文に `## {name}` の節がない\n    直し方: PR テンプレートの節を残して埋める"
            )
        elif not filled(parts[name]):
            found.append(f"`## {name}` が空\n    直し方: 書くことがなければ「なし」と書く")
    if NO_ISSUE_LABEL not in labels and not ISSUE_LINK.search(COMMENT.sub("", body)):
        found.append(
            "Issue につながっていない\n"
            f"    直し方: 本文に `Closes #<番号>` を書く。Issue のない小さな修正なら `{NO_ISSUE_LABEL}` ラベルを付ける"
        )
    return found


def main(env: Mapping[str, str] | None = None) -> int:
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    e = os.environ if env is None else env
    labels = [x.strip() for x in e.get("PR_LABELS", "").split(",") if x.strip()]
    found = problems(e.get("PR_TITLE", ""), e.get("PR_BODY", ""), e.get("PR_AUTHOR", ""), labels)
    for p in found:
        print(f"✗ {p}")
    if not found:
        print("✓ PR のタイトルと本文は約束の形になっている")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
