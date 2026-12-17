"""mise.toml のツールで新しい版が出ているものを一覧にする（ADR-0014）。

`mise run tools:outdated` は表を表示するだけ。
CI（.github/workflows/mise-audit.yml の月次実行）は `--issue` を付け、一覧を 1 つの Issue にまとめる。
同じ題名の Issue が開いていれば本文を書き換え、古いツールがなくなれば閉じる。
版を上げるのは人（またはエージェントの PR）。ここでは知らせるだけにする。
"""

from __future__ import annotations

import argparse
import io
import json
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, cast

ISSUE_TITLE = "mise のツールに新しい版があります"
# Databricks Runtime 18 LTS に合わせて 3.12 に留める（ADR-0003）。メジャーを上げる提案は出さない
HELD = {"python"}


@dataclass(frozen=True)
class Outdated:
    name: str
    requested: str
    current: str
    newest: str


def parse(raw: str) -> list[Outdated]:
    """`mise outdated --bump --json` の出力を読む。版が上がらないものと HELD は除く。"""
    data: Any = json.loads(raw or "{}")
    entries = cast(
        list[object],
        list(cast(dict[str, object], data).values()) if isinstance(data, dict) else list(data),
    )
    result: list[Outdated] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        item = cast(dict[str, Any], entry)
        name = str(item.get("name", ""))
        current = str(item.get("current") or "")
        newest = str(item.get("bump") or item.get("latest") or "")
        if not name or name in HELD or not newest or newest == current:
            continue
        result.append(Outdated(name, str(item.get("requested", "")), current, newest))
    return sorted(result, key=lambda o: o.name)


def render(items: Sequence[Outdated]) -> str:
    lines = [
        "`mise outdated --bump` で、`mise.toml` に書いた版より新しい版が見つかりました。",
        "",
        "| ツール | mise.toml | 入っている版 | 最新 |",
        "| --- | --- | --- | --- |",
    ]
    lines += [f"| {o.name} | {o.requested} | {o.current} | {o.newest} |" for o in items]
    lines += [
        "",
        "上げ方: `mise.toml` の版を書き換え、`mise install` と `mise run check` を通して PR を出す。",
        "公開から 1 日以上たった版を選ぶ（ADR-0013）。python は 3.12 に留める（ADR-0003）。",
        "",
        "この Issue は `.github/workflows/mise-audit.yml` が毎月更新します。",
    ]
    return "\n".join(lines)


def gh(*args: str, body: dict[str, str] | None = None) -> Any:
    exe = shutil.which("gh")
    if exe is None:
        raise SystemExit("gh が見つからない")
    cmd = [exe, "api", *args]
    payload = None
    if body is not None:
        cmd += ["--input", "-"]
        payload = json.dumps(body)
    out = subprocess.run(cmd, input=payload, capture_output=True, text=True, check=True).stdout
    return json.loads(out) if out.strip() else None


def sync_issue(items: Sequence[Outdated]) -> str:
    issues = cast(list[dict[str, Any]], gh("repos/{owner}/{repo}/issues?state=open&per_page=100"))
    existing = next((i for i in issues if i.get("title") == ISSUE_TITLE), None)
    if not items:
        if existing is None:
            return "古いツールはない"
        gh(
            "-X",
            "PATCH",
            f"repos/{{owner}}/{{repo}}/issues/{existing['number']}",
            body={"state": "closed"},
        )
        return f"#{existing['number']} を閉じた"
    text = render(items)
    if existing is None:
        created = gh("repos/{owner}/{repo}/issues", body={"title": ISSUE_TITLE, "body": text})
        return f"#{created['number']} を作った"
    gh("-X", "PATCH", f"repos/{{owner}}/{{repo}}/issues/{existing['number']}", body={"body": text})
    return f"#{existing['number']} を更新した"


def main(argv: Sequence[str] | None = None) -> int:
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="mise のツールの新しい版を一覧にする")
    parser.add_argument(
        "--issue", action="store_true", help="結果を GitHub Issue にまとめる（CI 用）"
    )
    opts = parser.parse_args(argv)
    mise = shutil.which("mise")
    if mise is None:
        print("mise が見つからない", file=sys.stderr)
        return 1
    raw = subprocess.run(
        [mise, "outdated", "--bump", "--json", "--no-global"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    items = parse(raw)
    print(render(items) if items else "古いツールはない")
    if opts.issue:
        print(sync_issue(items))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
