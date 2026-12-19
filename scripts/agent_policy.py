"""エージェントに実行させないコマンドの一覧（.agents/policy.toml）を、各ハーネスの設定へ書き出す（ADR-0013）。

- Claude Code: .claude/settings.json の permissions.deny / ask のうち `Bash(...)` の項目を置き換える
- Codex: .codex/rules/default.rules（prefix_rule）を作り直す

agents_sync.py から呼ぶ（`mise run agents:sync` で書き出し、`mise run check` で一致を検査）。
codex が PATH にあれば `codex execpolicy check` で、各規則の例のコマンドが実際に止まることも確かめる。
"""

from __future__ import annotations

import itertools
import json
import shutil
import subprocess
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parent.parent
POLICY = ROOT / ".agents" / "policy.toml"
CLAUDE_SETTINGS = ROOT / ".claude" / "settings.json"
CODEX_RULES = ROOT / ".codex" / "rules" / "default.rules"
DECISIONS = ("forbidden", "prompt")

Pattern = list[str | list[str]]


@dataclass
class Rule:
    pattern: Pattern
    decision: str
    justification: str

    def commands(self) -> list[list[str]]:
        """配列の要素（「どれか」）を展開した、具体的なコマンドの並び。"""
        options = [p if isinstance(p, list) else [p] for p in self.pattern]
        return [list(c) for c in itertools.product(*options)]


@dataclass
class Policy:
    rules: list[Rule]
    claude_only_deny: list[str]


def load_policy(path: Path = POLICY) -> Policy:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    rules: list[Rule] = []
    for raw in cast("list[dict[str, Any]]", data.get("rule", [])):
        pattern = cast("Pattern", raw["pattern"])
        decision = str(raw.get("decision", "forbidden"))
        if decision not in DECISIONS:
            raise ValueError(f"policy.toml: decision は {DECISIONS} のどれか（{pattern}）")
        rules.append(Rule(pattern, decision, str(raw.get("justification", ""))))
    claude_only = cast("dict[str, Any]", data.get("claude_only", {}))
    return Policy(rules, [str(x) for x in cast("list[object]", claude_only.get("deny", []))])


# ---- Claude Code ----


def claude_entries(policy: Policy) -> dict[str, list[str]]:
    """permissions の deny / ask に入れる `Bash(...)` の項目。"""
    out: dict[str, list[str]] = {"deny": [], "ask": []}
    for rule in policy.rules:
        key = "deny" if rule.decision == "forbidden" else "ask"
        for cmd in rule.commands():
            joined = " ".join(cmd)
            out[key] += [f"Bash({joined})", f"Bash({joined} *)"]
    out["deny"] += policy.claude_only_deny
    return {k: sorted(set(v)) for k, v in out.items()}


def merged_settings(settings: dict[str, Any], policy: Policy) -> dict[str, Any]:
    """settings の permissions のうち Bash の項目だけを policy から作り直す（Read / Edit などは残す）。"""
    permissions = cast("dict[str, Any]", settings.setdefault("permissions", {}))
    for key, entries in claude_entries(policy).items():
        current = [str(x) for x in cast("list[object]", permissions.get(key, []))]
        kept = [x for x in current if not x.startswith("Bash(")]
        permissions[key] = kept + entries
    return settings


def render_claude(policy: Policy) -> str:
    settings = cast("dict[str, Any]", json.loads(CLAUDE_SETTINGS.read_text(encoding="utf-8")))
    return json.dumps(merged_settings(settings, policy), ensure_ascii=False, indent=2) + "\n"


# ---- Codex ----


def starlark(value: str | list[str] | Pattern) -> str:
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    return "[" + ", ".join(starlark(v) for v in value) + "]"


def render_codex(policy: Policy) -> str:
    lines = [
        "# 生成物。正本は .agents/policy.toml（`mise run agents:sync` で作り直す。直接編集しない）",
        "",
    ]
    for rule in policy.rules:
        example = " ".join(rule.commands()[0])
        lines += [
            "prefix_rule(",
            f"    pattern = {starlark(rule.pattern)},",
            f"    decision = {starlark(rule.decision)},",
            f"    justification = {starlark(rule.justification)},",
            f"    match = [{starlark(example)}],",
            ")",
            "",
        ]
    return "\n".join(lines)


# ---- 書き出しと検査 ----


def write(policy: Policy | None = None) -> None:
    policy = policy or load_policy()
    CLAUDE_SETTINGS.write_text(render_claude(policy), encoding="utf-8", newline="\n")
    CODEX_RULES.parent.mkdir(parents=True, exist_ok=True)
    CODEX_RULES.write_text(render_codex(policy), encoding="utf-8", newline="\n")


def codex_decision(command: list[str]) -> str | None:
    """`codex execpolicy check` が返す決定（allow / prompt / forbidden）。codex がなければ None。"""
    exe = shutil.which("codex")
    if exe is None:
        return None
    proc = subprocess.run(
        [exe, "execpolicy", "check", "--rules", str(CODEX_RULES), "--", *command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    for decision in ("forbidden", "prompt", "allow"):
        if f'"{decision}"' in proc.stdout:
            return decision
    return "unknown"


def problems() -> list[str]:
    try:
        policy = load_policy()
    except (OSError, ValueError, KeyError, tomllib.TOMLDecodeError) as e:
        return [f".agents/policy.toml が読めない（{e}）"]
    found: list[str] = []
    hint = "`mise run agents:sync` で作り直す（正本は .agents/policy.toml）"
    if CLAUDE_SETTINGS.read_text(encoding="utf-8") != render_claude(policy):
        found.append(f".claude/settings.json の Bash の permissions が policy.toml と違う。{hint}")
    if not CODEX_RULES.is_file() or CODEX_RULES.read_text(encoding="utf-8") != render_codex(policy):
        found.append(f".codex/rules/default.rules が policy.toml と違う。{hint}")
        return found
    for rule in policy.rules:
        cmd = rule.commands()[0]
        got = codex_decision(cmd)
        if got is not None and got != rule.decision:
            found.append(
                f"codex execpolicy check: `{' '.join(cmd)}` が {got}（期待 {rule.decision}）"
            )
    return found
