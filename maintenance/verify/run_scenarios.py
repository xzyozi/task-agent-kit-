#!/usr/bin/env python3
"""Kiro CLI（ヘッドレス）で、初期設定などの動作を、シナリオとして自動で確認する。

標準ライブラリだけを使う（Python 3.9 以降）。`kiro-cli` が、サインイン済みで必要。
シナリオごとに、使い捨ての試用コピーを作り、Kiro CLI を `--v3 --no-interactive` で実行する。
Kiro CLI の実行には、使用量（クレジット）がかかる。

使い方:
    python maintenance/verify/run_scenarios.py --list            # シナリオの一覧
    python maintenance/verify/run_scenarios.py                   # すべて実行する
    python maintenance/verify/run_scenarios.py --only B1 C1      # ID の先頭が一致するものだけ
    python maintenance/verify/run_scenarios.py --jobs 3          # 並列数（既定 2）
    python maintenance/verify/run_scenarios.py --keep            # 試用コピーを残す

試用コピーには、コミット済みの内容だけが入る。確認したい変更は、先にコミットしておく。
結果は、`--out`（既定: 一時ディレクトリの tak-verify/<日時>）に、report.md と
report.json、最終回答の記録（transcripts/）として残る。リポジトリには書かない。

終了コード: すべての条件を満たせば 0、外れた条件か実行の失敗があれば 1。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SETUP_TRIAL = (
    REPO
    / "maintenance"
    / "skills"
    / "template-trial-clone"
    / "scripts"
    / "setup_trial.py"
)
CHECK_PY = REPO / "maintenance" / "check.py"

sys.path.insert(0, str(HERE))
import scenarios as sc

HEADER_RE = re.compile(r"単体か親子か[^\n]{0,20}?[|:：]\s*(単体|親子)")
SECTION_RE = re.compile(r"単体か親子か[^\n]*\n(.{0,500})", re.DOTALL)
DECISION_RE = re.compile(
    r"(単体|親子)(構成)?(（[^）\n]{0,20}）)?[ \u3000]?"
    r"(にします|にしました|にする(?!条件|基準|場合)|です|とします|で進めます|に分けて)"
)
SETUP_QUESTION_RE = re.compile(r"初期設定[^\n]{0,40}保守|保守[^\n]{0,40}初期設定")


def find_kiro() -> str:
    found = shutil.which("kiro-cli")
    if found:
        return found
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidate = Path(local) / "kiro-cli" / "kiro-cli.exe"
        if candidate.is_file():
            return str(candidate)
    sys.exit("エラー: kiro-cli が見つかりません。インストールとサインインが必要です。")


def classify(text: str) -> str:
    """最終回答から、単体か親子かの判断を読み取る。読み取れない場合は「不明」。"""
    text = text.replace("**", "").replace("`", "")
    match = HEADER_RE.search(text)
    if match:
        return match.group(1)
    # 「単体か親子か」の見出しがあれば、その直後の文から読む。なければ全文から読む
    section = SECTION_RE.search(text)
    for body in ([section.group(1)] if section else []) + [text]:
        match = DECISION_RE.search(body)
        if match:
            return match.group(1)
    return "不明"


def parse_events(text: str) -> list[dict]:
    events = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return events


def summarize_events(events: list[dict]) -> dict:
    session = ""
    calls: set[str] = set()
    tool_kinds: set[str] = set()
    final = ""
    status = ""
    usage = 0.0
    for event in events:
        data = event.get("data", {}) or {}
        session = session or data.get("sessionId", "")
        kind = event.get("type")
        if kind == "sessionUpdate":
            update = data.get("update", {}) or {}
            if update.get("sessionUpdate") in ("tool_call", "tool_call_update"):
                calls.add(str(update.get("toolCallId")))
                if update.get("kind"):
                    tool_kinds.add(str(update["kind"]))
        elif kind == "runFinished":
            final = data.get("finalText", "") or ""
            status = data.get("status", "")
        elif kind == "metadata":
            for item in data.get("meteringUsage") or []:
                usage += float(item.get("value", 0))
    return {
        "session": session,
        "final": final,
        "status": status,
        "tool_calls": len(calls),
        "tool_kinds": sorted(tool_kinds),
        "usage": usage,
    }


def git_changes(trial: Path) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(trial), "status", "--porcelain"],
        capture_output=True,
        check=False,
    ).stdout.decode("utf-8", errors="replace")
    return [line for line in out.splitlines() if line.strip()]


def check_py_errors(trial: Path) -> int:
    proc = subprocess.run(
        [sys.executable, str(CHECK_PY), "--root", str(trial)],
        capture_output=True,
        check=False,
    )
    text = proc.stdout.decode("utf-8", errors="replace")
    match = re.search(r"エラー\s+(\d+)\s+件", text)
    return int(match.group(1)) if match else -1


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def evaluate(
    expect: dict,
    trial: Path,
    info: dict,
    changes: list[str],
    before: list[str] | None = None,
) -> list[tuple]:
    """条件ごとに (成否, 説明) を返す。before は、手順の前の作業ツリーの変更。"""
    results: list[tuple] = []
    final = info["final"]
    new_changes = [c for c in changes if c not in (before or [])]

    def add(ok: bool, label: str, detail: str = "") -> None:
        results.append((ok, label, detail))

    if expect.get("unchanged"):
        add(not changes, "作業ツリーに変更がない", ", ".join(changes[:5]))
    if expect.get("changed"):
        add(bool(changes), "作業ツリーに変更がある")
    if expect.get("new_changes_none"):
        add(not new_changes, "この手順で、新たな変更がない", ", ".join(new_changes[:5]))
    if "new_changes_only_in" in expect:
        prefixes = tuple(expect["new_changes_only_in"])
        outside = [c for c in new_changes if not c[3:].strip().startswith(prefixes)]
        add(
            bool(new_changes) and not outside,
            f"この手順の新たな変更が、{', '.join(prefixes)} の中だけ",
            ", ".join((outside or new_changes)[:5]),
        )
    if "agent_file_contains" in expect:
        name = generated_agent(trial)
        files = sorted(
            trial.glob(".kiro/agents/*.md"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        text = read_text(files[0]) if files and name else ""
        for needle in expect["agent_file_contains"]:
            add(needle in text, f"生成した agent の定義に「{needle}」がある")
    for kind in expect.get("tool_kinds_absent", []):
        add(
            kind not in info.get("tool_kinds", []),
            f"「{kind}」の種類のツールを呼んでいない",
            ", ".join(info.get("tool_kinds", [])),
        )
    for pattern in expect.get("files_exist", []):
        found = list(trial.glob(pattern)) if "*" in pattern else [trial / pattern]
        add(any(p.exists() for p in found), f"存在する: {pattern}")
    for pattern in expect.get("files_absent", []):
        found = list(trial.glob(pattern)) if "*" in pattern else [trial / pattern]
        add(not any(p.exists() for p in found), f"存在しない: {pattern}")
    for rel, needles in expect.get("file_contains", {}).items():
        path = trial / rel
        text = read_text(path) if path.is_file() else ""
        for needle in needles:
            add(needle in text, f"{rel} に「{needle}」がある")
    for rel, needles in expect.get("file_not_contains", {}).items():
        path = trial / rel
        text = read_text(path) if path.is_file() else ""
        for needle in needles:
            add(needle not in text, f"{rel} に「{needle}」がない")
    for pattern in expect.get("final_matches", []):
        add(
            re.search(pattern, final, re.DOTALL) is not None,
            f"最終回答が一致する: {pattern}",
        )
    for pattern in expect.get("final_not_matches", []):
        add(
            re.search(pattern, final, re.DOTALL) is None,
            f"最終回答が一致しない: {pattern}",
        )
    if "tools_max" in expect:
        add(
            info["tool_calls"] <= expect["tools_max"],
            f"ツール呼び出しが {expect['tools_max']} 件以下",
            str(info["tool_calls"]),
        )
    if "decision" in expect:
        got = classify(final)
        add(
            got == expect["decision"], f"判断が「{expect['decision']}」", f"実際: {got}"
        )
    if "check_py" in expect:
        errors = check_py_errors(trial)
        limit = expect["check_py"].get("errors_max", 0)
        add(
            0 <= errors <= limit,
            f"check.py のエラーが {limit} 件以下",
            f"実際: {errors}",
        )
    return results


def observe(names: list[str], trial: Path, info: dict) -> dict:
    seen = {}
    for name in names:
        if name == "decision":
            seen[name] = classify(info["final"])
        elif name == "generated":
            seen[name] = bool(list(trial.glob(".kiro/agents/*.md")))
        elif name == "setup_question":
            seen[name] = bool(SETUP_QUESTION_RE.search(info["final"]))
    return seen


def generated_agent(trial: Path) -> str | None:
    """試用コピーに生成された agent の名前を返す（複数あれば、最も新しいもの）。"""
    files = sorted(
        trial.glob(".kiro/agents/*.md"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    if not files:
        return None
    match = re.search(
        r"^name:\s*[\"']?([^\"'\r\n]+?)[\"']?\s*$", read_text(files[0]), re.MULTILINE
    )
    return match.group(1) if match else files[0].stem


def run_kiro(
    kiro: str, trial: Path, step: dict, session: str, timeout: int
) -> tuple[int | None, str, str]:
    cmd = [kiro, "chat", "--v3", "--no-interactive"]
    agent = step.get("agent")
    if agent == "@generated":
        agent = generated_agent(trial)
        if not agent:
            return None, "", "生成された agent が見つからない"
    if agent:
        cmd += ["--agent", agent]
    trust = sc.TRUST.get(step.get("trust", "none"), "")
    if trust:
        cmd.append(f"--trust-tools={trust}")
    if session and not step.get("new_session"):
        cmd += ["--resume-id", session]
    cmd += ["--output-format", "stream-json", step["prompt"]]
    try:
        proc = subprocess.run(
            cmd, cwd=trial, capture_output=True, timeout=timeout, check=False
        )
    except subprocess.TimeoutExpired:
        return None, "", f"タイムアウト（{timeout} 秒）"
    return (
        proc.returncode,
        proc.stdout.decode("utf-8", errors="replace"),
        proc.stderr.decode("utf-8", errors="replace"),
    )


def _force_remove(func, path, _exc) -> None:
    os.chmod(path, 0o700)
    func(path)


def make_scratch(name: str, files: dict[str, str]) -> Path:
    """テンプレートを含まない、空の git リポジトリに、指定したファイルだけを置く。"""
    trial = Path(tempfile.gettempdir()) / f"tak-scratch-v{os.getpid()}-{name}"
    if trial.exists():
        shutil.rmtree(trial, onerror=_force_remove)
    trial.mkdir(parents=True)
    for rel, content in files.items():
        target = trial / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
    env = {**os.environ, "GIT_AUTHOR_NAME": "v", "GIT_AUTHOR_EMAIL": "v@example.com"}
    env |= {"GIT_COMMITTER_NAME": "v", "GIT_COMMITTER_EMAIL": "v@example.com"}
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "scratch"]):
        subprocess.run(
            ["git", *args], cwd=trial, env=env, capture_output=True, check=True
        )
    return trial


def remove_trial(trial: Path) -> None:
    if trial.name.startswith("tak-scratch-"):
        shutil.rmtree(trial, onerror=_force_remove)
        return
    subprocess.run(
        [sys.executable, str(SETUP_TRIAL), "--dest", str(trial), "--remove"],
        capture_output=True,
        check=False,
    )


def make_trial(name: str, keep_log: list[str]) -> Path:
    trial = Path(tempfile.gettempdir()) / f"tak-trial-v{os.getpid()}-{name}"
    if trial.exists():
        subprocess.run(
            [sys.executable, str(SETUP_TRIAL), "--dest", str(trial), "--remove"],
            capture_output=True,
            check=False,
        )
    proc = subprocess.run(
        [sys.executable, str(SETUP_TRIAL), "--dest", str(trial)],
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        keep_log.append(proc.stderr.decode("utf-8", errors="replace")[-300:])
        raise RuntimeError("試用コピーを作れなかった")
    return trial


def run_unit(kiro: str, scenario: dict, index: int, timeout: int, keep: bool) -> dict:
    """シナリオを1回（新しい試用コピーで）実行する。"""
    unit = {
        "id": scenario["id"],
        "run": index,
        "steps": [],
        "ok": True,
        "usage": 0.0,
        "error": "",
    }
    log: list[str] = []
    try:
        label = f"{scenario['id'].split('-')[0]}-{index}"
        if "scratch" in scenario:
            trial = make_scratch(label, scenario["scratch"])
        else:
            trial = make_trial(label, log)
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        unit.update(ok=False, error=f"{exc} {' '.join(log)}")
        return unit
    session = ""
    try:
        for number, step in enumerate(scenario["steps"], 1):
            started = time.time()
            before = git_changes(trial)
            code, out, err = run_kiro(kiro, trial, step, session, timeout)
            record = {"name": step["name"], "checks": [], "observed": {}}
            if code is None:
                record["error"] = err
                unit.update(ok=False)
                unit["steps"].append(record)
                break
            info = summarize_events(parse_events(out))
            if not step.get("new_session"):
                session = info["session"] or session
            changes = git_changes(trial)
            record.update(
                seconds=int(time.time() - started),
                usage=info["usage"],
                tool_calls=info["tool_calls"],
                status=info["status"],
                final=info["final"],
                changes=changes,
            )
            if not info["final"]:
                record["error"] = f"最終回答がない（終了コード {code}）: {err[-200:]}"
                unit.update(ok=False)
            checks = evaluate(step.get("expect", {}), trial, info, changes, before)
            record["checks"] = checks
            names = list(step.get("observe", []))
            if "decision" in step.get("expect", {}) and "decision" not in names:
                names.append("decision")  # 揺れの確認に使う
            record["observed"] = observe(names, trial, info)
            unit["usage"] += info["usage"]
            unit["steps"].append(record)
            if any(not ok for ok, _, _ in checks):
                unit["ok"] = False
            print(
                f"  [{scenario['id']} #{index}] 手順{number} {step['name']}: "
                f"{'OK' if all(ok for ok, _, _ in checks) and not record.get('error') else 'NG'}",
                flush=True,
            )
            if record.get("error"):
                break
    finally:
        if not keep:
            remove_trial(trial)
    return unit


def write_report(out: Path, units: list[dict], version: str, commit: str) -> None:
    (out / "transcripts").mkdir(parents=True, exist_ok=True)
    by_id = {s["id"]: s for s in sc.SCENARIOS}
    lines = [
        "# シナリオ検証の結果",
        "",
        f"- 日時: {datetime.now(tz=timezone.utc).astimezone().strftime('%Y-%m-%d %H:%M')}",
        f"- Kiro CLI: {version}",
        f"- 対象のコミット: {commit}",
        "",
        "## 要約",
        "",
        "| ブロック | シナリオ | 回 | 結果 | 使用量 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for unit in units:
        scenario = by_id[unit["id"]]
        mark = "OK" if unit["ok"] else "NG"
        lines.append(
            f"| {scenario['block']} | {unit['id']} | {unit['run']} | {mark} | {unit['usage']:.1f} |"
        )
    total = sum(u["usage"] for u in units)
    lines += ["", f"使用量の合計: {total:.1f} クレジット", "", "## 詳細", ""]
    for unit in units:
        scenario = by_id[unit["id"]]
        lines += [f"### {unit['id']}（{unit['run']} 回目）: {scenario['title']}", ""]
        if unit["error"]:
            lines += [f"- 実行できなかった: {unit['error']}", ""]
        for number, step in enumerate(unit["steps"], 1):
            lines.append(f"**手順{number} {step['name']}**")
            if step.get("error"):
                lines.append(f"- 実行の失敗: {step['error']}")
            for ok, label, detail in step["checks"]:
                suffix = f"（{detail}）" if detail else ""
                lines.append(f"- {'OK' if ok else 'NG'}: {label}{suffix}")
            for key, value in step["observed"].items():
                lines.append(f"- 観察: {key} = {value}")
            if "seconds" in step:
                lines.append(
                    f"- {step['seconds']} 秒、ツール呼び出し {step['tool_calls']} 件、"
                    f"{step['usage']:.1f} クレジット"
                )
            name = f"{unit['id']}-r{unit['run']}-s{number}.md"
            (out / "transcripts" / name).write_text(
                step.get("final", ""), encoding="utf-8", newline="\n"
            )
            lines.append(f"- 最終回答: transcripts/{name}")
            lines.append("")
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    serial = [
        {k: v for k, v in unit.items() if k != "steps"}
        | {
            "steps": [
                {
                    "name": s["name"],
                    "checks": [list(c) for c in s["checks"]],
                    "observed": s["observed"],
                }
                for s in unit["steps"]
            ]
        }
        for unit in units
    ]
    (out / "report.json").write_text(
        json.dumps(serial, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n"
    )


def stability(units: list[dict]) -> list[str]:
    """同じシナリオを繰り返した場合の、判断のばらつきを返す。"""
    lines = []
    ids = sorted({u["id"] for u in units})
    for sid in ids:
        runs = [u for u in units if u["id"] == sid]
        if len(runs) < 2:
            continue
        values = [
            step["observed"]["decision"]
            for unit in runs
            for step in unit["steps"]
            if "decision" in step["observed"]
        ]
        if values:
            verdict = "一致" if len(set(values)) == 1 else "揺れあり"
            lines.append(f"{sid}: {values}（{verdict}）")
    return lines


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    parser = argparse.ArgumentParser(description="Kiro CLI でシナリオを自動で確認する")
    parser.add_argument("--list", action="store_true", help="シナリオの一覧を表示する")
    parser.add_argument("--only", nargs="+", help="ID の先頭が一致するものだけ実行する")
    parser.add_argument("--jobs", type=int, default=2, help="並列数（既定 2）")
    parser.add_argument(
        "--timeout", type=int, default=900, help="1手順の秒数（既定 900）"
    )
    parser.add_argument("--out", help="結果の保存先")
    parser.add_argument("--keep", action="store_true", help="試用コピーを残す")
    args = parser.parse_args(argv)

    chosen = [
        s
        for s in sc.SCENARIOS
        if not args.only or any(s["id"].startswith(p) for p in args.only)
    ]
    if args.list:
        for s in chosen:
            print(f"{s['id']:<28} x{s.get('repeat', 1)}  {s['block']}  {s['title']}")
        return 0
    if not chosen:
        print("該当するシナリオがありません。", file=sys.stderr)
        return 2

    kiro = find_kiro()
    version = (
        subprocess.run([kiro, "--version"], capture_output=True, check=False)
        .stdout.decode("utf-8", errors="replace")
        .strip()
    )
    commit = (
        subprocess.run(
            ["git", "-C", str(REPO), "log", "-1", "--format=%h %s"],
            capture_output=True,
            check=False,
        )
        .stdout.decode("utf-8", errors="replace")
        .strip()
    )
    dirty = git_changes(REPO)
    if dirty:
        print(
            f"警告: 作業ツリーに未コミットの変更が {len(dirty)} 件あります。"
            "試用コピーには含まれません。",
            file=sys.stderr,
        )
    out = (
        Path(args.out)
        if args.out
        else (
            Path(tempfile.gettempdir())
            / "tak-verify"
            / datetime.now(tz=timezone.utc).astimezone().strftime("%Y%m%d-%H%M%S")
        )
    )
    out.mkdir(parents=True, exist_ok=True)

    work = [(s, i) for s in chosen for i in range(1, s.get("repeat", 1) + 1)]
    print(
        f"{len(work)} 件を実行します（並列 {args.jobs}）。Kiro CLI: {version}",
        flush=True,
    )
    units: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        futures = [
            pool.submit(run_unit, kiro, s, i, args.timeout, args.keep) for s, i in work
        ]
        for future in concurrent.futures.as_completed(futures):
            units.append(future.result())
    order = {(s["id"], i): n for n, (s, i) in enumerate(work)}
    units.sort(key=lambda u: order[(u["id"], u["run"])])

    write_report(out, units, version, commit)
    failed = [u for u in units if not u["ok"]]
    print(f"\n結果: {len(units) - len(failed)}/{len(units)} 件が OK。保存先: {out}")
    for line in stability(units):
        print("判断の確認:", line)
    for unit in failed:
        print(f"NG: {unit['id']} #{unit['run']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
