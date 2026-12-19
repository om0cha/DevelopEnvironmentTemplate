"""開発環境の診断。`mise run doctor` から呼ぶ。

標準ライブラリだけで書く（setup 前でも、Mac / Windows のどちらでも動かすため）。
出力は「問題の箇所と直し方」だけに絞り、エージェントが読んで自己修正できるようにする。
終了コード: 0 = 問題なし, 1 = 必須項目に問題あり。
"""

from __future__ import annotations

# >>> stack:databricks
import configparser

# <<< stack:databricks
import io
import os
import platform
import re
import shutil
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IS_WINDOWS = platform.system() == "Windows"
IN_CI = os.environ.get("CI", "").lower() == "true"


@dataclass(frozen=True)
class Tool:
    """mise.toml の [tools] のキーと、実行ファイル名・版の取り方の対応。"""

    key: str
    command: str
    version_args: tuple[str, ...]


TOOLS = (
    Tool("python", "python", ("--version",)),
    Tool("node", "node", ("--version",)),
    Tool("uv", "uv", ("--version",)),
    Tool("npm:pnpm", "pnpm", ("--version",)),
    Tool("aws-cli", "aws", ("--version",)),
    # >>> stack:databricks
    Tool("databricks-cli", "databricks", ("--version",)),
    # <<< stack:databricks
    Tool("gh", "gh", ("--version",)),
    Tool("gitleaks", "gitleaks", ("version",)),
)

# git に入れてはいけないファイル（ADR-0010）
NEVER_COMMIT = (".env", "mise.local.toml")


@dataclass
class Report:
    errors: list[str]
    warnings: list[str]

    def error(self, what: str, fix: str) -> None:
        self.errors.append(f"{what}\n    直し方: {fix}")

    def warn(self, what: str, fix: str) -> None:
        self.warnings.append(f"{what}\n    直し方: {fix}")


def run(*args: str) -> str | None:
    """コマンドを実行して標準出力を返す。失敗したら None。"""
    exe = shutil.which(args[0])
    if exe is None:
        return None
    try:
        result = subprocess.run(
            [exe, *args[1:]], capture_output=True, text=True, timeout=30, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return (result.stdout or result.stderr).strip()


def expected_versions() -> dict[str, str]:
    with (ROOT / "mise.toml").open("rb") as f:
        return {k: str(v) for k, v in tomllib.load(f).get("tools", {}).items()}


def first_version(text: str) -> str | None:
    match = re.search(r"\d+\.\d+(?:\.\d+)?", text)
    return match.group(0) if match else None


def version_matches(actual: str, expected: str) -> bool:
    """mise の版指定（"3.12" のような前方一致を含む）に合っているか。"""
    if expected == "latest":
        return True
    return actual == expected or actual.startswith(expected + ".")


def check_mise(report: Report) -> None:
    if shutil.which("mise") is None:
        report.error(
            "mise が見つからない",
            "Mac: `brew install mise` / Windows: `winget install jdx.mise` の後、シェルで `mise activate` を有効にする",
        )


def check_tools(report: Report) -> None:
    expected = expected_versions()
    for tool in TOOLS:
        want = expected.get(tool.key)
        if want is None:
            continue
        out = run(tool.command, *tool.version_args)
        if out is None:
            report.error(
                f"{tool.command} が見つからない（mise.toml: {tool.key} = {want}）", "`mise install`"
            )
            continue
        have = first_version(out)
        if have is None or not version_matches(have, want):
            report.error(
                f"{tool.command} の版が違う（期待 {want}, 実際 {have}）",
                "`mise install` の後、mise が有効なシェルで実行しているか確認する（`mise doctor`）",
            )


def venv_python_version(venv: Path) -> str | None:
    """.venv の Python の版。pyvenv.cfg は uv だと "3.12" のように略すことがあるので、実際に起動して聞く。"""
    for exe in (venv / "bin" / "python", venv / "Scripts" / "python.exe"):
        if exe.is_file():
            out = run(str(exe), "-c", "import platform; print(platform.python_version())")
            return out or None
    return None


def mise_python_version() -> str | None:
    out = run("mise", "current", "python")
    return first_version(out) if out else None


def check_setup(report: Report) -> None:
    venv = ROOT / ".venv"
    if not venv.is_dir():
        report.error("Python の仮想環境（.venv）がない", "`mise run setup`")
    else:
        # uv が mise の Python でなく別の Python（uv が自分で入れたものなど）で .venv を作ると、
        # CI とパッチ版がずれる。doctor 自身は .venv の Python で動くので、mise に版を聞く
        have, want = venv_python_version(venv), mise_python_version()
        if have is not None and want is not None and have != want:
            report.error(
                f".venv の Python が mise の Python と違う（.venv {have}, mise {want}）",
                "`.venv` フォルダを消してから `mise run setup`",
            )
    if not (ROOT / "node_modules").is_dir():
        report.error("Node の依存（node_modules）がない", "`mise run setup`")


def check_git(report: Report) -> None:
    autocrlf = run("git", "config", "--get", "core.autocrlf")
    if autocrlf == "true":
        report.warn(
            "git の core.autocrlf が true（改行は .gitattributes で LF に固定している）",
            "`git config core.autocrlf false`",
        )
    if IS_WINDOWS and run("git", "config", "--get", "core.longpaths") != "true":
        report.warn(
            "Windows で長いパスが扱えない設定（node_modules で失敗しやすい）",
            "`git config --global core.longpaths true`",
        )


def env_keys(path: Path) -> set[str]:
    """KEY=VALUE 形式のファイルから、コメントでない行のキーを集める。値は読まない。"""
    if not path.is_file():
        return set()
    keys: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            keys.add(line.split("=", 1)[0].removeprefix("export ").strip())
    return keys


def check_secrets(report: Report) -> None:
    tracked = run("git", "ls-files", "--", *NEVER_COMMIT)
    if tracked:
        names = ", ".join(tracked.splitlines())
        report.error(
            f"秘密情報を置くファイルが git の管理下にある: {names}",
            f"`git rm --cached {names}` でコミット対象から外し、値が漏れていればローテーションする",
        )

    missing = env_keys(ROOT / ".env.example") - env_keys(ROOT / ".env")
    if missing:
        report.warn(
            f".env に未設定のキーがある: {', '.join(sorted(missing))}",
            "`.env.example` を参考に `.env` へ追加する",
        )

    if not IN_CI and os.environ.get("AWS_ACCESS_KEY_ID"):
        report.warn(
            "AWS の長期アクセスキーが環境変数にある（このテンプレートはプロファイルを使う）",
            "AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY を外し、`aws sso login` を使う",
        )


# エージェントに渡すと危ない権限セット・ロールの名前（守りの本体は IAM。ADR-0013）
BROAD_ROLE = re.compile(r"admin|poweruser|fullaccess|owner", re.IGNORECASE)


def role_name(arn: str) -> str:
    """`arn:aws:sts::123:assumed-role/AWSReservedSSO_ReadOnly_abc/user` → `AWSReservedSSO_ReadOnly_abc`。"""
    parts = arn.split(":", 5)
    resource = parts[5] if len(parts) == 6 else ""
    kind, _, rest = resource.partition("/")
    if kind == "assumed-role":
        return rest.split("/", 1)[0]
    return resource


def is_broad_role(arn: str) -> bool:
    return bool(BROAD_ROLE.search(role_name(arn))) or arn.endswith(":root")


def check_profiles(report: Report) -> None:
    """AWS（と Databricks）のプロファイルがあるか。CI では使わないので検査しない。"""
    if IN_CI:
        return

    aws_profile = os.environ.get("AWS_PROFILE")
    profiles = run("aws", "configure", "list-profiles")
    if aws_profile and profiles is not None and aws_profile not in profiles.splitlines():
        report.warn(
            f"AWS プロファイル `{aws_profile}` がない",
            f"`aws configure sso --profile {aws_profile}` で作り、`aws sso login` する。"
            "別名を使うなら mise.local.toml の AWS_PROFILE を変える",
        )

    if aws_profile and profiles is not None and aws_profile in profiles.splitlines():
        arn = run("aws", "sts", "get-caller-identity", "--query", "Arn", "--output", "text")
        if arn is not None and is_broad_role(arn):
            report.warn(
                f"AWS プロファイル `{aws_profile}` のロールが広い権限に見える（{role_name(arn)}）",
                "エージェントが使うプロファイルは ReadOnly の権限セットか dev アカウントに限る。"
                "デプロイは CI の OIDC ロールが行う（ADR-0013）",
            )
    # >>> stack:databricks

    dbx_profile = os.environ.get("DATABRICKS_CONFIG_PROFILE")
    cfg_path = Path(os.environ.get("DATABRICKS_CONFIG_FILE", Path.home() / ".databrickscfg"))
    if dbx_profile:
        cfg = configparser.ConfigParser()
        cfg.read(cfg_path, encoding="utf-8")
        if not cfg.has_section(dbx_profile):
            report.warn(
                f"Databricks プロファイル `{dbx_profile}` がない（{cfg_path}）",
                f"`databricks auth login --host <ワークスペースURL> --profile {dbx_profile}`。"
                "別名を使うなら mise.local.toml の DATABRICKS_CONFIG_PROFILE を変える",
            )
    # <<< stack:databricks


def codex_trusted(config_text: str, project: Path) -> bool:
    """~/.codex/config.toml の [projects."<パス>"] に trust_level = "trusted" があるか。"""
    try:
        data = tomllib.loads(config_text)
    except tomllib.TOMLDecodeError:
        return False
    projects = data.get("projects", {})
    if not isinstance(projects, dict):
        return False
    want = os.path.normcase(str(project.resolve()))
    for path, cfg in projects.items():  # pyright: ignore[reportUnknownVariableType]
        if not isinstance(cfg, dict) or cfg.get("trust_level") != "trusted":  # pyright: ignore[reportUnknownMemberType]
            continue
        if os.path.normcase(str(Path(str(path)).expanduser().resolve())) == want:  # pyright: ignore[reportUnknownArgumentType]
            return True
    return False


def check_agents(report: Report) -> None:
    """エージェントのハーネスがこのリポジトリの設定を読める状態か。CI では検査しない。"""
    if IN_CI:
        return
    if shutil.which("codex"):
        home = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
        cfg = home / "config.toml"
        text = cfg.read_text(encoding="utf-8") if cfg.is_file() else ""
        if not codex_trusted(text, ROOT):
            report.warn(
                "Codex がこのリポジトリを trust していない（.codex/config.toml と hooks が無視される）",
                "リポジトリで `codex` を起動し、trust の確認に同意する",
            )
    if not pre_commit_installed():
        report.warn("git hook（prek）が入っていない", "`mise run setup`")


def pre_commit_installed(root: Path = ROOT) -> bool:
    """prek の pre-commit hook が入っているか。

    Git 2.54 以降の prek は hook を git config（`hook.<名前>.event = pre-commit`）に登録し、
    `.git/hooks/` にファイルを作らない。古い Git ではファイル（shim）を置く。両方を見る。
    """
    events = run("git", "-C", str(root), "config", "--get-regexp", r"^hook\..*\.event$")
    if events and any(line.split()[-1] == "pre-commit" for line in events.splitlines()):
        return True
    return pre_commit_hook(root).is_file()


def pre_commit_hook(root: Path = ROOT) -> Path:
    """pre-commit hook の場所。core.hooksPath と worktree（.git がファイル）も git に解決させる。"""
    path = run("git", "-C", str(root), "rev-parse", "--git-path", "hooks/pre-commit")
    if path is None:
        return root / ".git" / "hooks" / "pre-commit"
    hook = Path(path)
    return hook if hook.is_absolute() else root / hook


def main() -> int:
    # Windows の既定コードページでも日本語を出せるようにする
    stdout: object = sys.stdout
    if isinstance(stdout, io.TextIOWrapper):
        stdout.reconfigure(encoding="utf-8")
    report = Report(errors=[], warnings=[])
    check_mise(report)
    check_tools(report)
    check_setup(report)
    check_git(report)
    check_secrets(report)
    check_profiles(report)
    check_agents(report)

    for item in report.warnings:
        print(f"[warn]  {item}")
    for item in report.errors:
        print(f"[error] {item}")

    if report.errors:
        print(f"doctor: {len(report.errors)} 件の問題があります")
        return 1
    print(f"doctor: OK（警告 {len(report.warnings)} 件, {platform.system()} {os.name}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
