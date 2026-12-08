#!/usr/bin/env python3
"""ブランチの差分とコミットから、PR のタイトルと本文の骨格を作る。標準ライブラリだけを使う（Python 3.9 以降）。

機械的に作れる欄（概要の元になる材料、変更内容、検証）を埋める。判断が要る欄
（変更しないもの、補足の中身）は「（要記入）」として残す。コミット、push、PR の作成はしない。
git は読み取りのコマンドだけを使う。

使い方:
    python maintenance/pr_draft.py --base origin/develop
    python maintenance/pr_draft.py --base origin/develop --head HEAD --no-check

出力は、PR の画面にそのまま貼れる Markdown。注意が必要な点（`Closes #N` が効かない、
追跡先が base になっている、未コミットの変更がある、など）は、「補足」に出す。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections import Counter, OrderedDict
from pathlib import Path

TITLE_LIMIT = 70
CLOSING_RE = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)", re.IGNORECASE
)
TYPE_RE = re.compile(r"^\[([A-Za-z]+)\]\s*(.*)$")
MOJIBAKE_RE = re.compile(r"[縺繧繝郢][\u3000-\u9fff]")
TODO = "（要記入）"


def git(root: Path, *args: str, check: bool = True) -> str:
    proc = subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=root,
        capture_output=True,
        check=False,
    )
    if check and proc.returncode != 0:
        raise SystemExit(
            f"git {' '.join(args)} に失敗しました:\n{proc.stderr.decode('utf-8', 'replace')}"
        )
    return proc.stdout.decode("utf-8", "replace").strip()


def parse_commits(raw: str) -> list[dict[str, str]]:
    commits = []
    for chunk in raw.split("\x1e"):
        chunk = chunk.strip("\n")
        if not chunk.strip():
            continue
        sha, subject, body = (chunk.split("\x1f") + ["", ""])[:3]
        commits.append(
            {"sha": sha.strip(), "subject": subject.strip(), "body": body.strip()}
        )
    return commits


BULLET_RE = re.compile(r"^\s*[-*]\s+(.*\S)\s*$")


def split_first_paragraph(body: str) -> tuple[str, list[str]]:
    """本文の最初の段落（地の文）と、最初の箇条書きの項目を返す。

    箇条書きは、最初の段落の後半にあっても、次の段落にあってもよい。
    字下げした続きの行は、直前の項目に足す。
    """
    paragraphs = body.split("\n\n")
    prose = []
    for line in paragraphs[0].splitlines():
        if BULLET_RE.match(line):
            break
        prose.append(line)
    bullets: list[str] = []
    for para in paragraphs:
        lines = para.splitlines()
        start = next((i for i, x in enumerate(lines) if BULLET_RE.match(x)), None)
        if start is None:
            continue
        for line in lines[start:]:
            m = BULLET_RE.match(line)
            if m:
                bullets.append(m.group(1))
            else:
                bullets[-1] += line.strip()
        break
    return "\n".join(prose), bullets


def shorten(text: str, limit: int = 160) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def first_paragraph(body: str, limit: int = 160) -> str:
    # 日本語の文は、改行を空白に置き換えると不自然になる。英数字どうしの境目だけ空白を残す。
    paragraph = re.sub(
        r"(?<=[A-Za-z0-9])\n(?=[A-Za-z0-9])", " ", split_first_paragraph(body)[0]
    )
    paragraph = paragraph.replace("\n", "")
    paragraph = re.sub(
        r"^(Closes|Fixes|Resolves)\s+#\d+\s*$", "", paragraph, flags=re.IGNORECASE
    ).strip()
    return paragraph if len(paragraph) <= limit else paragraph[: limit - 1] + "…"


def group_files(numstat: str) -> OrderedDict[str, list[str]]:
    groups: OrderedDict[str, list[str]] = OrderedDict()
    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        added, deleted, path = parts
        top = path.split("/")[0] + "/" if "/" in path else "（ルート）"
        counts = "（バイナリ）" if added == "-" else f"（+{added}/-{deleted}）"
        groups.setdefault(top, []).append(f"`{path}`{counts}")
    return groups


def build_title(commits: list[dict[str, str]]) -> tuple[str, list[str]]:
    notes = []
    if len(commits) == 1:
        title = commits[0]["subject"]
    else:
        kinds = Counter(
            m.group(1) for c in commits if (m := TYPE_RE.match(c["subject"]))
        )
        kind = kinds.most_common(1)[0][0] if kinds else "other"
        title = f"[{kind}] {TODO}"
        notes.append(
            f"コミットが {len(commits)} 件あるため、タイトルは要約が必要。最も多い種別は `[{kind}]`。"
        )
    if len(title) >= TITLE_LIMIT:
        notes.append(
            f"タイトルが {TITLE_LIMIT} 文字以上（{len(title)} 文字）。短くする。"
        )
    return title, notes


def collect_notes(
    root: Path, base: str, head: str, commits: list[dict[str, str]]
) -> list[str]:
    notes: list[str] = []
    issues = sorted(
        {
            n
            for c in commits
            for n in CLOSING_RE.findall(c["subject"] + "\n" + c["body"])
        },
        key=int,
    )
    if issues:
        default = git(
            root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD", check=False
        )
        base_name = base.removeprefix("origin/")
        default_name = default.removeprefix("origin/")
        refs = "、".join(f"#{n}" for n in issues)
        if default_name and base_name != default_name:
            notes.append(
                f"コミットに `Closes` などで {refs} を書いているが、base が既定のブランチ"
                f"（`{default_name}`）ではないため、マージしても issue は自動で閉じない。"
            )
        else:
            notes.append(f"マージすると {refs} が自動で閉じる。")
    branch = git(root, "branch", "--show-current", check=False)
    if branch and head == "HEAD":
        upstream = git(
            root,
            "rev-parse",
            "--abbrev-ref",
            "--symbolic-full-name",
            "@{u}",
            check=False,
        )
        if upstream and upstream.replace("origin/", "", 1) == base.replace(
            "origin/", "", 1
        ):
            notes.append(
                f"このブランチの追跡先が base（`{upstream}`）になっている。引数なしの push は base に入る。"
                "送り先を明示して push する。"
            )
    dirty = [
        line
        for line in git(root, "status", "--porcelain", check=False).splitlines()
        if line.strip()
    ]
    if dirty:
        notes.append(f"未コミットの変更が {len(dirty)} 件ある。PR には含まれない。")
    if any(MOJIBAKE_RE.search(c["subject"]) for c in commits):
        notes.append(
            "コミットの件名が文字化けしている可能性がある。保存された内容を確認する。"
        )
    merges = int(
        git(root, "rev-list", "--count", "--merges", f"{base}..{head}", check=False)
        or 0
    )
    if merges:
        notes.append(f"範囲にマージコミットが {merges} 件ある。概要には載せていない。")
    return notes


def run_check(root: Path) -> str:
    script = root / "maintenance" / "check.py"
    if not script.is_file():
        return "- （`maintenance/check.py` がないため、機械的な確認は実行していない）"
    proc = subprocess.run(
        [sys.executable, str(script), "--format", "pr"],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return (
        proc.stdout.strip()
        or f"- `maintenance/check.py` の出力が空だった（終了コード {proc.returncode}）"
    )


def render(root: Path, base: str, head: str, with_check: bool) -> str:
    git(root, "rev-parse", "--verify", f"{base}^{{commit}}")
    git(root, "rev-parse", "--verify", f"{head}^{{commit}}")
    raw = git(
        root,
        "log",
        "--reverse",
        "--no-merges",
        "--format=%h%x1f%s%x1f%b%x1e",
        f"{base}..{head}",
    )
    commits = parse_commits(raw)
    if not commits:
        raise SystemExit(
            f"{base}..{head} にコミットがありません。base と head を確認してください。"
        )

    title, title_notes = build_title(commits)
    notes = title_notes + collect_notes(root, base, head, commits)
    groups = group_files(git(root, "diff", "--numstat", f"{base}...{head}"))

    summary: list[str] = []
    for c in commits[:30]:
        subject = TYPE_RE.sub(r"\2", c["subject"]).strip() or c["subject"]
        detail = first_paragraph(c["body"])
        summary.append(f"- {subject}" + (f"。{detail}" if detail else ""))
        summary.extend(
            f"  - {shorten(b)}" for b in split_first_paragraph(c["body"])[1][:6]
        )

    changes = []
    for top, files in groups.items():
        shown = "、".join(files[:6]) + (
            f" ほか {len(files) - 6} 件" if len(files) > 6 else ""
        )
        changes.append(f"- `{top}`: {shown}")

    lines = [
        "**Title**",
        "",
        "```text",
        title,
        "```",
        "",
        "**Body**",
        "",
        "```markdown",
        "## 概要",
        "",
        *summary,
        "",
        "## 変更内容",
        "",
        *changes,
        "",
        "## 変更しないもの",
        "",
        f"- {TODO}",
        "",
        "## 検証",
        "",
        run_check(root) if with_check else f"- {TODO}",
        "",
        "## 補足",
        "",
        *([f"- {n}" for n in notes] or [f"- {TODO}"]),
        "```",
    ]
    if len(commits) > 30:
        lines.append(
            f"\n（コミットが {len(commits)} 件あるため、概要には先頭の30件だけを載せた）"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            # Windows では、改行が CRLF に変換される。PR に貼る文なので、LF に固定する
            stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="PR のタイトルと本文の骨格を作る")
    parser.add_argument(
        "--base", required=True, help="PR の base（例: origin/develop）"
    )
    parser.add_argument("--head", default="HEAD", help="PR の head（既定: HEAD）")
    parser.add_argument("--no-check", action="store_true", help="check.py を実行しない")
    parser.add_argument(
        "--root", help="リポジトリのルート（既定: このスクリプトの親の親）"
    )
    args = parser.parse_args(argv)
    root = (
        Path(args.root).resolve()
        if args.root
        else Path(__file__).resolve().parent.parent
    )
    print(render(root, args.base, args.head, not args.no_check))
    return 0


if __name__ == "__main__":
    sys.exit(main())
