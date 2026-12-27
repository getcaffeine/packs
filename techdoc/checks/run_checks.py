#!/usr/bin/env python3
"""Runs the team-techdoc maintenance checks before the agent, so it only reads their results.

Usage: run_checks.py <out dir>          (from the project root)

Writes, in <out dir>:
  git.txt          HEAD, the techdoc_commit of docs/techdoc/index.md, files changed since then
  tasks.txt        the project's Taskfile tasks
  <check>.txt      one per command run: command, exit, duration, files it changed, output tail
  INDEX.md         one row per check of checks.md, run here or left to inspection
A copy goes to $CAFFEINE_LOGDIR/checks, so the run's logs keep what the agent read.

A command that changes files is recorded, and those files are put back as they were, so the pull
request holds the docs only. A tool or task that does not exist is "not found", never an error.
Which tasks run, when the project has them (an alias counts):
  audit          `audit`, else `audit:default`
  API docs       `gen:api-docs`
  lint           `lint`, else `lint:default`
  tests          the first of `test`, `test:default`, `test:unit`, `test:all`, plus `js:test` or
                 `front:test`; else up to two `<x>:test` that need no cluster (not it/e2e/ui/perf)
  dependencies   `deps:outdated` or `outdated`, else `cargo outdated` / `pnpm outdated`
  Containerfile  `trivy config` on each Containerfile / Dockerfile git tracks (5 at most)
CHECK_AUDIT, CHECK_API_DOCS, CHECK_LINT, CHECK_TEST and CHECK_DEPS replace a choice: task names
separated by spaces, or `-` to run none. An unrendered `{{...}}` counts as unset.

Environment: CHECK_TIMEOUT (seconds per command, default 600), CHECK_TAIL (lines kept, default 150).
Standard library only.
"""

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

TIMEOUT = int(os.environ.get("CHECK_TIMEOUT", "600"))
TAIL = int(os.environ.get("CHECK_TAIL", "150"))
ROOT = Path.cwd()


def sh(args, timeout=60):
    """Runs a short command; returns (exit, output) or (None, '') when it cannot start."""
    try:
        p = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr)
    except (OSError, subprocess.TimeoutExpired):
        return None, ""


def is_git():
    return sh(["git", "rev-parse", "--is-inside-work-tree"])[0] == 0


def dirty(out_dir):
    """Paths git reports as changed or untracked (one per file), with a hash of their content."""
    code, out = sh(["git", "status", "--porcelain", "--untracked-files=all", "-z"])
    if code != 0:
        return {}
    files = {}
    entries = out.split("\0")
    i = 0
    while i < len(entries):
        e = entries[i]
        i += 1
        if len(e) < 4:
            continue
        status, path = e[:2], e[3:]
        if status[0] in "RC":  # a rename is followed by its source path
            i += 1
        if path.startswith(".agent/") or path.startswith(out_dir + "/"):
            continue
        p = ROOT / path
        try:
            digest = hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "missing"
        except OSError:
            digest = "unreadable"
        files[path] = (status, digest)
    return files


def restore(path, status):
    """Puts back a file that was clean before the command."""
    if status == "??":
        p = ROOT / path
        if p.is_file() or p.is_symlink():
            p.unlink()
        elif p.is_dir():
            shutil.rmtree(p)
        return
    sh(["git", "checkout", "--", path])


def run(args):
    """Runs one check command in its own process group. Returns (exit or None on timeout, output, secs)."""
    t0 = time.time()
    p = subprocess.Popen(args, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, errors="replace", start_new_session=True)
    try:
        out, _ = p.communicate(timeout=TIMEOUT)
        return p.returncode, out, time.time() - t0
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        return None, out, time.time() - t0


def tail(text):
    lines = text.rstrip("\n").splitlines()
    cut = len(lines) > TAIL
    return ("[… %d earlier lines cut]\n" % (len(lines) - TAIL) if cut else "") + "\n".join(lines[-TAIL:])


def first_error_line(text):
    for line in text.splitlines():
        if re.search(r"\b0 \S+ (failed|errors?)\b|\bno (errors?|failures?)\b", line, re.I):
            continue  # "0 chart(s) failed" is a success
        if re.match(r"\s*(Checking|Compiling|Downloaded|Downloading|Fresh|Locking|Adding)\s", line):
            continue  # cargo progress: `Checking quick-error v1.2.3` names a crate, not an error
        # `-` is a word character here: `quick-error` or `fail-fast` are names, not findings.
        if re.search(r"(?<![\w-])(error|fail(ed|ure|ing)?|critical|high)(?![\w-])|vulnerab|panicked", line, re.I):
            return line.strip()[:200]
    lines = [l for l in text.splitlines() if l.strip()]
    return lines[-1].strip()[:200] if lines else ""


def techdoc_commit():
    index = ROOT / "docs/techdoc/index.md"
    if not index.is_file():
        return None
    m = re.search(r"^techdoc_commit:\s*['\"]?([0-9a-f]{7,40})", index.read_text(errors="replace"), re.M)
    return m.group(1) if m else None


def task_names():
    """Task names and their aliases, or None without `task`."""
    if not shutil.which("task"):
        return None
    code, out = sh(["task", "--list-all", "--json"])
    if code != 0:
        return []
    try:
        names = []
        for t in json.loads(out).get("tasks", []):
            names.append(t["name"])
            names.extend(a for a in t.get("aliases") or [] if a not in names)
        return names
    except (ValueError, KeyError, TypeError):
        return []


def override(var):
    """CHECK_* from the environment: a list of tasks, [] for `-`, None when unset."""
    v = os.environ.get(var, "").strip()
    if not v or v.startswith("{{"):
        return None
    return [] if v == "-" else v.split()


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: run_checks.py <out dir>")
    out_dir = sys.argv[1].rstrip("/")
    out = ROOT / out_dir
    out.mkdir(parents=True, exist_ok=True)
    git = is_git()
    today = time.strftime("%Y-%m-%d")

    # What changed since the docs were last generated.
    lines = []
    if git:
        head = sh(["git", "rev-parse", "HEAD"])[1].strip()
        lines.append(f"HEAD: {head}")
        sha = techdoc_commit()
        if sha is None:
            lines.append("techdoc_commit: none (docs/techdoc/index.md missing or without it): regenerate everything")
        elif sh(["git", "cat-file", "-e", sha + "^{commit}"])[0] != 0:
            lines.append(f"techdoc_commit: {sha}, not in this clone's history: regenerate everything")
        else:
            changed = sh(["git", "diff", "--name-only", f"{sha}..HEAD"])[1].strip()
            lines.append(f"techdoc_commit: {sha}")
            lines.append(f"files changed since {sha}:")
            lines.append(changed or "(none)")
    else:
        lines.append("not a git repository")
    (out / "git.txt").write_text("\n".join(lines) + "\n")

    tasks = task_names()
    (out / "tasks.txt").write_text(
        "task not installed\n" if tasks is None else ("\n".join(tasks) + "\n" if tasks else "no Taskfile tasks\n")
    )
    tasks = tasks or []

    # The checks of team-techdoc's checks.md that run a command: (row, file, command or None, why not).
    def first(*names):
        return next((n for n in names if n in tasks), None)

    def slug(t):
        return re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-")

    planned = []

    def by_tasks(row, var, default, why):
        chosen = override(var)
        if chosen is None:
            chosen = default
        elif chosen and not shutil.which("task"):
            planned.append((row, slug(row), None, "task not installed"))
            return
        if not chosen:
            planned.append((row, slug(row), None, why if override(var) is None else f"skipped ({var}=-)"))
        for t in chosen:
            planned.append((row, slug(row) + ("" if len(chosen) == 1 else "-" + slug(t)), ["task", t], None))

    a = first("audit", "audit:default")
    by_tasks("Audit", "CHECK_AUDIT", [a] if a else [], "no `audit` task")
    by_tasks("API docs generation", "CHECK_API_DOCS", ["gen:api-docs"] if "gen:api-docs" in tasks else [], "no `gen:api-docs` task")
    a = first("lint", "lint:default")
    by_tasks("Lint", "CHECK_LINT", [a] if a else [], "no `lint` task")
    tests = [t for t in [first("test", "test:default", "test:unit", "test:all"), first("js:test", "front:test")] if t]
    if not tests:
        skip = ("it:", "e2e", "ui:", "perf", "envtest", "integration")
        tests = [t for t in tasks if t.endswith(":test") and not t.startswith(skip)][:2]
    by_tasks("Tests", "CHECK_TEST", tests, "no test task")

    _, tracked = sh(["git", "ls-files"]) if git else (None, "")
    containers = [f for f in tracked.splitlines() if re.search(r"(^|/)(Containerfile|Dockerfile)(\.[^/]*)?$", f)][:5]
    if not containers:
        planned.append(("Containerfile", "trivy", None, "no Containerfile"))
    for f in containers:
        name = "trivy" if len(containers) == 1 else "trivy-" + slug(f)
        planned.append(("Containerfile", name, ["trivy", "config", f] if shutil.which("trivy") else None, f"trivy not available ({f})"))

    deps = override("CHECK_DEPS")
    d = first("deps:outdated", "outdated")
    if deps is not None or d:
        by_tasks("Dependencies", "CHECK_DEPS", [d] if d else [], "no outdated task")
    else:
        if (ROOT / "Cargo.toml").is_file():
            ok = shutil.which("cargo") and sh(["cargo", "outdated", "--version"])[0] == 0
            planned.append(("Dependencies", "cargo-outdated", ["cargo", "outdated", "--root-deps-only"] if ok else None, "cargo-outdated not installed"))
        if (ROOT / "package.json").is_file():
            planned.append(("Dependencies", "pnpm-outdated", ["pnpm", "outdated"] if shutil.which("pnpm") else None, "pnpm not installed"))

    rows = []
    for row, name, cmd, why in planned:
        if cmd is None:
            rows.append((row, "—", f"not found: {why}", "", ""))
            continue
        print(f"{row}: {' '.join(cmd)}", flush=True)
        before = dirty(out_dir) if git else {}
        code, output, secs = run(cmd)
        after = dirty(out_dir) if git else {}
        restored, left = [], []
        for path, (status, digest) in after.items():
            if path not in before:
                restore(path, status)
                restored.append(path)
            elif before[path][1] != digest:
                left.append(path)  # already changed before the run: not ours to put back
        for path in before:
            if path not in after:
                left.append(path)
        result = f"timed out after {TIMEOUT} s" if code is None else ("pass" if code == 0 else f"fail (exit {code})")
        changes = []
        if restored:
            changes.append("changed, then restored: " + ", ".join(sorted(restored)))
        if left:
            changes.append("changed a file that was already modified (left as is): " + ", ".join(sorted(left)))
        last = [l for l in output.splitlines() if l.strip()]
        first = "" if code == 0 else (("last line: " + last[-1].strip()[:180]) if code is None and last else first_error_line(output))
        # The INDEX quotes `first`: keep it in the record too, even when the tail cut it.
        (out / f"{name}.txt").write_text(
            f"check: {row}\ncommand: {' '.join(cmd)}\nresult: {result}\ndate: {today}\nduration: {secs:.1f} s\n"
            f"files changed by the command: {'; '.join(changes) or 'none'}\n"
            f"first error line: {first or 'none'}\n"
            f"--- output (last {TAIL} lines) ---\n{tail(output)}\n"
        )
        rows.append((row, f"`{' '.join(cmd)}`", result, "; ".join(changes), first))

    inspect = ["CI/CD", "Automated review", "Commit hooks"]
    index = [
        f"# Maintenance checks run on {today}",
        "",
        "Run by the pipeline before you, from the project root. Each command's full record is in "
        "`<name>.txt` next to this file. Do not run them again.",
        "",
        "| Check | Command | Result | Files changed | First relevant line |",
        "|---|---|---|---|---|",
    ]
    for row, cmd, result, changes, first in rows:
        index.append(f"| {row} | {cmd} | {result} | {changes or 'none'} | {first.replace('|', '/')} |")
    index += ["", "Inspection only, no command (read the files): " + ", ".join(inspect) + ".", ""]
    (out / "INDEX.md").write_text("\n".join(index))
    # caffeine keeps only the top-level files of .agent/ in the run's logs: keep a copy there.
    logdir = os.environ.get("CAFFEINE_LOGDIR")
    if logdir and Path(logdir).is_dir():
        shutil.copytree(out, Path(logdir) / "checks", dirs_exist_ok=True)
    print(f"{len([r for r in rows if r[1] != '—'])} command(s) run, results in {out_dir}/INDEX.md")


if __name__ == "__main__":
    main()
