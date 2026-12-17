"""mise.toml のツールの既知の脆弱性を `mise audit` で調べ、直せるものがあれば失敗する（ADR-0014）。

`mise audit` は修正版のない advisory でも失敗し、除外の仕組みもない。それでは CI が赤のままになり、
本当に直すべきものが埋もれる。そこで次のように分ける。

- 修正版がある: 失敗する（版を上げれば直る）。`mise upgrade --vulnerable` か mise.toml の書き換えで直す
- 修正版がない: 警告だけ出す。Security タブ（code scanning）には SARIF で全件が残るので、そこで追う
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, cast


@dataclass(frozen=True)
class Advisory:
    tool: str
    version: str
    id: str
    severity: str
    summary: str
    fixed: str

    def line(self) -> str:
        fix = f" → {self.fixed} で修正" if self.fixed else "（修正版なし）"
        return f"{self.tool} {self.version}: {self.id} [{self.severity}] {self.summary}{fix}"


def text(value: object) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in cast(list[object], value) if v)
    return "" if value is None else str(value)


def parse(raw: str) -> list[Advisory]:
    """`mise audit --json` の出力を読む。"""
    data: Any = json.loads(raw or "{}")
    if not isinstance(data, dict):
        return []
    vulns: object = cast(dict[str, object], data).get("vulnerabilities") or []
    result: list[Advisory] = []
    for entry in cast(list[object], vulns):
        if not isinstance(entry, dict):
            continue
        item = cast(dict[str, object], entry)
        result.append(
            Advisory(
                tool=text(item.get("tool")),
                version=text(item.get("version")),
                id=text(item.get("id")),
                severity=text(item.get("severity")) or "unknown",
                summary=text(item.get("summary")),
                fixed=text(item.get("fixed")),
            )
        )
    return result


def report(advisories: Sequence[Advisory]) -> tuple[list[str], int]:
    """表示する行と終了コード。修正版があるものが 1 件でもあれば 1。"""
    fixable = [a for a in advisories if a.fixed]
    unfixed = [a for a in advisories if not a.fixed]
    lines: list[str] = []
    if fixable:
        lines.append(
            "✗ 修正版がある脆弱性（版を上げる: `mise upgrade --vulnerable` か mise.toml を書き換える）"
        )
        lines += [f"    {a.line()}" for a in fixable]
    if unfixed:
        lines.append(
            "! 修正版がまだない脆弱性（Security タブで追う。修正版が出たらこの検査が失敗して知らせる）"
        )
        lines += [f"    {a.line()}" for a in unfixed]
    if not advisories:
        lines.append("✓ 既知の脆弱性はない")
    return lines, 1 if fixable else 0


def main(argv: Sequence[str] | None = None) -> int:
    del argv
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    mise = shutil.which("mise")
    if mise is None:
        print("mise が見つからない", file=sys.stderr)
        return 1
    # 脆弱性があると終了コード 1 になるので、終了コードではなく JSON で判断する
    result = subprocess.run(
        [mise, "audit", "--json", "--no-global"], capture_output=True, text=True, check=False
    )
    if not result.stdout.strip():
        print(result.stderr.strip() or "mise audit が結果を返さなかった", file=sys.stderr)
        return 1
    lines, code = report(parse(result.stdout))
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
