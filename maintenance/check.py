#!/usr/bin/env python3
"""リポジトリの機械的な確認をまとめて実行する。標準ライブラリだけを使う（Python 3.9 以降）。

確認する項目:
    encoding     UTF-8（BOM なし）・LF であること
    placeholder  中身を持つ二重波括弧のプレースホルダが、許可された場所の外にないこと
    setup        SETUP.md への言及が、状態に応じた許可範囲に収まっていること
    paths        文書がバッククォートで参照する、リポジトリ内のパスが実在すること
                 （状態が configured の間は、maintenance/ への参照は警告）
    frontmatter  agent・skill の定義と雛形の frontmatter が、YAML として不正でないこと
    list-form    match と exclude がリスト形式であること（文書の例を含む）
    table        Markdown の表の列幅（全角を2とする）が揃っていること（警告）
    python       Python ファイルの構文が正しいこと。ruff があれば、その指摘も警告として出す

使い方:
    python maintenance/check.py                 # 結果を表示する。エラーがあれば終了コード 1
    python maintenance/check.py --format pr     # PR 本文の「検証」欄に貼れる形で表示する
    python maintenance/check.py --format ci     # GitHub Actions の注釈つきで表示する
    python maintenance/check.py --strict        # 警告もエラーとして扱う
    python maintenance/check.py --root <path>   # 確認するリポジトリのルートを指定する

何も変更しない。読み取りだけを行う。
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

TEXT_SUFFIXES = {
    ".md",
    ".py",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".txt",
    ".ini",
    ".cfg",
}
TEXT_NAMES = {".gitignore", ".gitattributes", ".editorconfig", "LICENSE"}
ROOT_FILES = (
    "AGENTS.md",
    "PROJECT.md",
    "README.md",
    "CLAUDE.md",
    "GEMINI.md",
    "SETUP.md",
)
PATH_PREFIXES = ("references/", "templates/", "maintenance/")
# テンプレートの状態で、SETUP.md への言及を許す場所
SETUP_ALLOWED = (
    "SETUP.md",
    "AGENTS.md",
    "README.md",
    "references/skills.md",
    "maintenance/",
)
AGENT_DIRS = (".kiro/agents/", ".claude/agents/", ".gemini/agents/")
SKILL_DIR_MARKER = "/skills/"

CHECKS = (
    ("encoding", "文字コードと改行"),
    ("placeholder", "プレースホルダ"),
    ("setup", "SETUP.md への言及"),
    ("paths", "参照パスの実在"),
    ("frontmatter", "frontmatter の YAML"),
    ("list-form", "match と exclude のリスト形式"),
    ("table", "表の列幅"),
    ("python", "Python の構文"),
)

PLACEHOLDER_RE = re.compile(r"\{\{\s*[^}\s][^}]*\}\}")
CODE_SPAN_RE = re.compile(r"`[^`\n]*`")
BACKTICK_RE = re.compile(r"`([^`\n]+)`")
KEY_RE = re.compile(r"^([A-Za-z_][\w-]*):(?:[ \t]+(.*))?$")
LIST_KEY_RE = re.compile(r"^\s+(match|exclude):[ \t]*(.*)$")


@dataclass
class Finding:
    level: str  # "error" または "warning"
    check: str
    path: str
    line: int
    message: str


class Context:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.files = list_files(root)
        self.mode = detect_mode(root)
        self.findings: list[Finding] = []
        self._texts: dict[str, str] = {}

    def text(self, rel: str) -> str:
        if rel not in self._texts:
            self._texts[rel] = (
                (self.root / rel).read_bytes().decode("utf-8", errors="replace")
            )
        return self._texts[rel]

    def add(self, level: str, check: str, rel: str, line: int, message: str) -> None:
        self.findings.append(Finding(level, check, rel, line, message))

    @property
    def text_files(self) -> list[str]:
        return [f for f in self.files if is_text(f)]

    @property
    def md_files(self) -> list[str]:
        return [f for f in self.files if f.endswith(".md")]


def is_text(rel: str) -> bool:
    path = Path(rel)
    return path.suffix in TEXT_SUFFIXES or path.name in TEXT_NAMES


def list_files(root: Path) -> list[str]:
    """追跡済みと未追跡（無視されていないもの）のファイルを、ルートからの相対パスで返す。"""
    try:
        out = subprocess.run(
            [
                "git",
                "-c",
                "core.quotepath=false",
                "ls-files",
                "--cached",
                "--others",
                "--exclude-standard",
                "-z",
            ],
            cwd=root,
            capture_output=True,
            check=True,
        ).stdout
        names = [n for n in out.decode("utf-8").split("\0") if n]
    except (OSError, subprocess.CalledProcessError):
        names = [
            p.relative_to(root).as_posix()
            for p in root.rglob("*")
            if p.is_file() and ".git" not in p.relative_to(root).parts
        ]
    return sorted({n for n in names if (root / n).is_file()})


def detect_mode(root: Path) -> str:
    """PROJECT.md の状態を返す。template、configured、またはそれ以外（unknown）。"""
    path = root / "PROJECT.md"
    if not path.is_file():
        return "unknown"
    match = re.search(
        r"^- 状態:\s*(\S+)",
        path.read_text(encoding="utf-8", errors="replace"),
        re.MULTILINE,
    )
    return (
        match.group(1)
        if match and match.group(1) in ("template", "configured")
        else "unknown"
    )


def prose_lines(text: str):
    """コードブロックの外の行を (行番号, 行) で返す。"""
    in_fence = False
    for no, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield no, line


def yaml_block_lines(text: str):
    """```yaml のコードブロックの中の行を (行番号, 行) で返す。"""
    in_yaml = False
    in_other = False
    for no, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith("```"):
            if in_yaml or in_other:
                in_yaml = in_other = False
            elif stripped[3:].strip().lower() in ("yaml", "yml"):
                in_yaml = True
            else:
                in_other = True
            continue
        if in_yaml:
            yield no, line


def display_width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)


# ---------------------------------------------------------------- encoding
def check_encoding(ctx: Context) -> None:
    for rel in ctx.text_files:
        data = (ctx.root / rel).read_bytes()
        if data.startswith(b"\xef\xbb\xbf"):
            ctx.add("error", "encoding", rel, 1, "BOM がある。UTF-8（BOM なし）にする")
        if b"\r" in data:
            line = data[: data.index(b"\r")].count(b"\n") + 1
            ctx.add("error", "encoding", rel, line, "CR（CRLF）がある。LF にする")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            ctx.add(
                "error", "encoding", rel, 1, f"UTF-8 として読めない（{exc.reason}）"
            )


# ------------------------------------------------------------- placeholder
def placeholder_allowed(ctx: Context, rel: str) -> bool:
    if rel.startswith("templates/"):
        return True
    return rel == "PROJECT.md" and ctx.mode == "template"


def check_placeholder(ctx: Context) -> None:
    for rel in ctx.md_files:
        if placeholder_allowed(ctx, rel):
            continue
        for no, line in prose_lines(ctx.text(rel)):
            if PLACEHOLDER_RE.search(CODE_SPAN_RE.sub("", line)):
                ctx.add(
                    "error",
                    "placeholder",
                    rel,
                    no,
                    "中身を持つ二重波括弧のプレースホルダが残っている",
                )
        # frontmatter も対象にする（コードブロックの外にあるが、念のため全行を見る）


# ------------------------------------------------------------------- setup
def check_setup(ctx: Context) -> None:
    setup_exists = (ctx.root / "SETUP.md").is_file()
    for rel in ctx.md_files:
        if "SETUP.md" not in ctx.text(rel):
            continue
        # 該当する行をすべて報告する（最初の1行だけだと、直した後に次の行が現れる）
        for no, line in enumerate(ctx.text(rel).splitlines(), 1):
            if "SETUP.md" not in line:
                continue
            if ctx.mode == "template" and setup_exists:
                if not rel.startswith(SETUP_ALLOWED):
                    ctx.add(
                        "error",
                        "setup",
                        rel,
                        no,
                        "SETUP.md への言及が許可範囲の外にある（SETUP.md の削除後に参照先が失われる）",
                    )
            elif not setup_exists:
                level = "warning" if rel.startswith("maintenance/") else "error"
                ctx.add(
                    level,
                    "setup",
                    rel,
                    no,
                    "削除された SETUP.md への言及が残っている",
                )


# ------------------------------------------------------------------- paths
def path_candidate(token: str) -> str | None:
    token = re.sub(r"(#.*|:\d+(-\d+)?)$", "", token.strip())
    if not token or any(ch in token for ch in "<>*{}~|…") or "..." in token:
        return None
    if token.startswith(("http://", "https://")):
        return None
    if token in ROOT_FILES or token.startswith(PATH_PREFIXES):
        return token
    return None


def check_paths(ctx: Context) -> None:
    setup_exists = (ctx.root / "SETUP.md").is_file()
    for rel in ctx.md_files:
        if rel.startswith("templates/"):
            continue
        for no, line in prose_lines(ctx.text(rel)):
            for match in BACKTICK_RE.finditer(line):
                token = path_candidate(match.group(1))
                if token is None or (ctx.root / token.rstrip("/")).exists():
                    continue
                if token == "SETUP.md" and not setup_exists:
                    continue  # setup チェックが扱う
                # 運用開始後は maintenance/ が削除されていてよい。引用や説明の参照は警告にとどめる
                level = (
                    "warning"
                    if ctx.mode == "configured" and token.startswith("maintenance")
                    else "error"
                )
                ctx.add(level, "paths", rel, no, f"参照先が存在しない: {token}")


# ------------------------------------------------------------- frontmatter
def split_frontmatter(text: str):
    """frontmatter の行を (行番号, 行) のリストで返す。なければ None。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return [(n + 1, lines[n]) for n in range(1, idx)]
    return None


def quote_closes(value: str) -> bool:
    if value.startswith('"'):
        return re.fullmatch(r'"(?:[^"\\]|\\.)*"\s*(#.*)?', value) is not None
    return re.fullmatch(r"'(?:[^']|'')*'\s*(#.*)?", value) is not None


def value_problem(value: str):
    v = value.strip()
    if not v or v.startswith("{{"):
        return None
    first = v[0]
    if first in "\"'":
        return None if quote_closes(v) else ("error", "引用符が閉じていない")
    if first in "`@*&!":
        return (
            "error",
            f"YAML の予約記号（{first}）で始まっている。値全体を引用符で囲む",
        )
    if first in "|>[{":
        return None
    if re.search(r":(\s|$)", v):
        return (
            "error",
            "引用符のない値に「: 」（コロンと空白）がある。値全体を引用符で囲む",
        )
    if re.search(r"\s#", v):
        return (
            "warning",
            "引用符のない値に「 #」がある。以降はコメントとして切り捨てられる",
        )
    return None


def unquote(value: str) -> str:
    v = value.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def frontmatter_kind(rel: str) -> str | None:
    if rel.startswith("templates/") and rel.endswith(".md"):
        return "template"
    if rel.startswith(AGENT_DIRS) and rel.endswith(".md"):
        return "kiro-agent" if rel.startswith(".kiro/") else "agent"
    if rel.endswith("/SKILL.md") and SKILL_DIR_MARKER in "/" + rel:
        return "skill"
    return None


def check_frontmatter(ctx: Context) -> None:
    for rel in ctx.md_files:
        kind = frontmatter_kind(rel)
        if kind is None:
            continue
        lines = split_frontmatter(ctx.text(rel))
        if lines is None:
            ctx.add(
                "error",
                "frontmatter",
                rel,
                1,
                "frontmatter（先頭の --- で囲まれた部分）がない",
            )
            continue
        values: dict[str, tuple[int, str]] = {}
        block_text: dict[str, list[str]] = {}
        current = None
        for no, line in lines:
            match = KEY_RE.match(line)
            if match:
                key, value = match.group(1), match.group(2) or ""
                values[key] = (no, value)
                current = key if value.strip()[:1] in ("|", ">") else None
                problem = value_problem(value)
                # 雛形では、警告を出さずにエラーだけを報告する（{{ }} の値は除外済み）
                if problem and (kind != "template" or problem[0] == "error"):
                    ctx.add(problem[0], "frontmatter", rel, no, f"{key}: {problem[1]}")
            elif current and (line.startswith((" ", "\t")) or not line.strip()):
                block_text.setdefault(current, []).append(line.strip())
            else:
                current = None
        required = (
            ("name", "description", "tools")
            if kind == "kiro-agent"
            else ("name", "description")
        )
        for key in required:
            if key not in values and kind != "template":
                ctx.add("error", "frontmatter", rel, 1, f"必須のキーがない: {key}")
        if kind == "skill" and "name" in values:
            name = unquote(values["name"][1])
            folder = rel.split("/")[-2]
            if name != folder:
                ctx.add(
                    "error",
                    "frontmatter",
                    rel,
                    values["name"][0],
                    f"name（{name}）がフォルダ名（{folder}）と一致しない",
                )
            if not re.fullmatch(r"[a-z0-9-]{1,64}", name):
                ctx.add(
                    "error",
                    "frontmatter",
                    rel,
                    values["name"][0],
                    "name は小文字・数字・ハイフンだけで、64文字以内にする",
                )
        if kind in ("kiro-agent", "agent") and "name" in values:
            name = unquote(values["name"][1])
            stem = Path(rel).stem
            if name != stem:
                ctx.add(
                    "warning",
                    "frontmatter",
                    rel,
                    values["name"][0],
                    f"name（{name}）がファイル名（{stem}）と一致しない",
                )
        if kind == "skill" and "description" in values:
            first = values["description"][1].strip()
            text = (
                " ".join(block_text.get("description", []))
                if first[:1] in ("|", ">")
                else unquote(first)
            )
            if len(text) > 1024:
                ctx.add(
                    "error",
                    "frontmatter",
                    rel,
                    values["description"][0],
                    f"description が1024文字を超えている（{len(text)}文字）",
                )


# --------------------------------------------------------------- list-form
def check_list_form(ctx: Context) -> None:
    for rel in ctx.md_files:
        text = ctx.text(rel)
        sources = []
        front = split_frontmatter(text)
        if front is not None and frontmatter_kind(rel) in ("kiro-agent", "agent"):
            sources.append(front)
        sources.append(list(yaml_block_lines(text)))
        seen: set[int] = set()
        for lines in sources:
            for no, line in lines:
                match = LIST_KEY_RE.match(line)
                if not match or no in seen:
                    continue
                seen.add(no)
                value = match.group(2).strip()
                if value and not value.startswith(("[", "-", "#")):
                    ctx.add(
                        "error",
                        "list-form",
                        rel,
                        no,
                        f"{match.group(1)} がリスト形式でない（文字列で書くと、Kiro が定義を認識しない）",
                    )


# ------------------------------------------------------------------- table
def check_table(ctx: Context) -> None:
    for rel in ctx.md_files:
        rows: list[tuple[int, list[int]]] = []
        for no, line in prose_lines(ctx.text(rel)):
            if line.startswith("|"):
                rows.append((no, [display_width(c) for c in line.split("|")[1:-1]]))
            elif rows:
                report_table(ctx, rel, rows)
                rows = []
        if rows:
            report_table(ctx, rel, rows)


def report_table(ctx: Context, rel: str, rows: list[tuple[int, list[int]]]) -> None:
    if len({tuple(widths) for _, widths in rows}) > 1:
        ctx.add(
            "warning",
            "table",
            rel,
            rows[0][0],
            "表の列幅が揃っていない（全角を2として数えた場合）",
        )


# ------------------------------------------------------------------ python
def check_python(ctx: Context) -> None:
    py_files = [f for f in ctx.files if f.endswith(".py")]
    for rel in py_files:
        try:
            compile(ctx.text(rel), rel, "exec")
        except SyntaxError as exc:
            ctx.add("error", "python", rel, exc.lineno or 1, f"構文エラー: {exc.msg}")
    ruff = shutil.which("ruff")
    if ruff and py_files:
        proc = subprocess.run(
            [ruff, "check", "--output-format", "concise", "--quiet", *py_files],
            cwd=ctx.root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,  # 指摘があると終了コードが 0 でなくなるが、警告として扱う
        )
        for raw in proc.stdout.splitlines():
            match = re.match(r"^(.+?):(\d+):\d+: (.+)$", raw.replace("\\", "/"))
            if match:
                ctx.add(
                    "warning",
                    "python",
                    match.group(1).replace(str(ctx.root).replace("\\", "/") + "/", ""),
                    int(match.group(2)),
                    f"ruff: {match.group(3)}",
                )


RUNNERS = (
    check_encoding,
    check_placeholder,
    check_setup,
    check_paths,
    check_frontmatter,
    check_list_form,
    check_table,
    check_python,
)


# ------------------------------------------------------------------ output
def summarize(ctx: Context, strict: bool) -> tuple[int, int, int]:
    errors = sum(1 for f in ctx.findings if f.level == "error")
    warnings = sum(1 for f in ctx.findings if f.level == "warning")
    failed = errors + (warnings if strict else 0)
    return errors, warnings, failed


def print_text(ctx: Context, fmt: str, strict: bool) -> None:
    for f in sorted(ctx.findings, key=lambda x: (x.path, x.line, x.check)):
        label = "ERROR" if f.level == "error" else "WARN "
        print(f"[{label}] {f.check:<11} {f.path}:{f.line}: {f.message}")
        if fmt == "ci":
            kind = "error" if f.level == "error" or strict else "warning"
            print(f"::{kind} file={f.path},line={f.line},title={f.check}::{f.message}")
    errors, warnings, _ = summarize(ctx, strict)
    print(f"確認したファイル: {len(ctx.files)} 件（状態: {ctx.mode}）")
    print(f"結果: エラー {errors} 件、警告 {warnings} 件")


def print_pr(ctx: Context, strict: bool) -> None:
    errors, warnings, failed = summarize(ctx, strict)
    names = "、".join(label for _, label in CHECKS)
    status = "成功" if not failed else "失敗"
    print(
        f"- `python maintenance/check.py`: {status}（エラー {errors} 件、警告 {warnings} 件、"
        f"{len(ctx.files)} ファイル）。確認項目: {names}。"
    )
    for f in sorted(ctx.findings, key=lambda x: (x.level != "error", x.path, x.line))[
        :12
    ]:
        label = "エラー" if f.level == "error" else "警告"
        print(f"  - {label}: `{f.path}:{f.line}` {f.message}")
    if len(ctx.findings) > 12:
        print(f"  - ほか {len(ctx.findings) - 12} 件")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            # Windows では改行が CRLF に変換される。出力を貼る用途があるので、LF に固定する
            stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(
        description="リポジトリの機械的な確認をまとめて実行する"
    )
    parser.add_argument(
        "--root", help="確認するリポジトリのルート（既定: このスクリプトの親の親）"
    )
    parser.add_argument("--format", choices=("text", "pr", "ci"), default="text")
    parser.add_argument("--strict", action="store_true", help="警告もエラーとして扱う")
    args = parser.parse_args(argv)

    root = (
        Path(args.root).resolve()
        if args.root
        else Path(__file__).resolve().parent.parent
    )
    if not root.is_dir():
        print(f"エラー: ルートが存在しません: {root}", file=sys.stderr)
        return 2
    ctx = Context(root)
    for runner in RUNNERS:
        runner(ctx)

    if args.format == "pr":
        print_pr(ctx, args.strict)
    else:
        print_text(ctx, args.format, args.strict)
    return 1 if summarize(ctx, args.strict)[2] else 0


if __name__ == "__main__":
    sys.exit(main())
