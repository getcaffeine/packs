#!/usr/bin/env python3
"""Collects the facts team-techdoc needs, so the agents read summaries instead of grepping.

Usage: repo_facts.py <out dir>          (from the project root)

Writes, in <out dir>:
  repo.md                 workspace members, CI workflows, hooks, mise tools, Containerfiles,
                          the README's start, and the docs/techdoc/ pages that already exist
  components.json         one entry per Cargo workspace member and pnpm / npm workspace package
  components/<id>.md      per component: manifest, internal and external dependencies, files,
                          public items, HTTP routes and environment variables found in its code

Everything comes from files git tracks, by pattern: a fact listed here exists in the code, but
the code may hold more than the patterns catch. Standard library only (Python 3.11+).
"""

import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import tomllib
except ImportError:  # Python < 3.11: no Cargo facts
    tomllib = None

ROOT = Path.cwd()
MAX_FILES = 120
MAX_ITEMS = 80


def tracked():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        return [l for l in out.splitlines() if l]
    except (OSError, subprocess.CalledProcessError):
        return [str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]


FILES = tracked()


def read(path, limit=200_000):
    try:
        return (ROOT / path).read_text(errors="replace")[:limit]
    except OSError:
        return ""


def under(prefix):
    prefix = prefix.rstrip("/") + "/"
    return [f for f in FILES if f.startswith(prefix)]


def slug(path):
    return re.sub(r"[^A-Za-z0-9]+", "-", path).strip("-").lower()


def expand(patterns):
    """Workspace member globs (`libs/*`) to the folders git tracks."""
    dirs = sorted({str(Path(f).parent) for f in FILES})
    out = []
    for p in patterns:
        p = p.rstrip("/")
        for d in dirs:
            if (d == p or fnmatch.fnmatch(d, p)) and d not in out:
                out.append(d)
    return out


# ---------- components ----------

def cargo_components():
    if tomllib is None or not (ROOT / "Cargo.toml").is_file():
        return []
    root = tomllib.loads(read("Cargo.toml"))
    members = expand(root.get("workspace", {}).get("members", []))
    if not members and "package" in root:
        members = ["."]
    comps = []
    for m in members:
        manifest = "Cargo.toml" if m == "." else f"{m}/Cargo.toml"
        if manifest not in FILES:
            continue
        try:
            c = tomllib.loads(read(manifest))
        except tomllib.TOMLDecodeError:
            continue
        pkg = c.get("package", {})
        deps = {}
        for section in ("dependencies", "dev-dependencies", "build-dependencies"):
            for name, spec in c.get(section, {}).items():
                deps.setdefault(name, section)
        kind = "rust " + ("bin" if (ROOT / m / "src/main.rs").is_file() or "bin" in c else "lib")
        comps.append({
            "id": slug(m) or "root",
            "path": m,
            "kind": kind,
            "name": pkg.get("name", Path(m).name),
            "description": pkg.get("description", "") if isinstance(pkg.get("description"), str) else "",
            "test_only": m.startswith(("tests/", "test/")) or "/tests/" in f"/{m}/",
            "deps": deps,
        })
    return comps


def js_components():
    patterns = []
    if "pnpm-workspace.yaml" in FILES:
        block = re.search(r"^packages:\s*\n((?:\s+-.*\n?)+)", read("pnpm-workspace.yaml"), re.M)
        if block:
            patterns = [m.strip().strip("'\"") for m in re.findall(r"-\s*(.+)", block.group(1))]
    elif "package.json" in FILES:
        try:
            ws = json.loads(read("package.json")).get("workspaces", [])
            patterns = ws.get("packages", []) if isinstance(ws, dict) else ws
        except ValueError:
            pass
    comps = []
    for d in expand(patterns):
        manifest = f"{d}/package.json"
        if manifest not in FILES:
            continue
        try:
            pkg = json.loads(read(manifest))
        except ValueError:
            continue
        deps = {}
        for section in ("dependencies", "devDependencies", "peerDependencies"):
            for name in pkg.get(section, {}) or {}:
                deps.setdefault(name, section)
        comps.append({
            "id": slug(d),
            "path": d,
            "kind": "js package",
            "name": pkg.get("name", Path(d).name),
            "description": pkg.get("description", ""),
            "test_only": False,
            "scripts": pkg.get("scripts", {}),
            "deps": deps,
        })
    return comps


ITEM = re.compile(r"^\s*pub(?:\([a-z]+\))?\s+(?:async\s+)?(fn|struct|enum|trait|type|const|mod)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M)
TS_ITEM = re.compile(r"^export\s+(?:default\s+)?(?:async\s+)?(function|class|const|interface|type)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M)
ROUTE = re.compile(r"""(#\[utoipa::path\([^\]]*?\)\]|#\[(?:get|post|put|patch|delete)\(\s*"[^"]*"|\.route\(\s*"[^"]*"|\.nest\(\s*"[^"]*"|path:\s*['"][^'"]+['"])""", re.S)
ENV = re.compile(r"""(?:env::var(?:_os)?\(\s*"([A-Z][A-Z0-9_]+)"|env\s*=\s*"([A-Z][A-Z0-9_]+)"|process\.env\.([A-Z][A-Z0-9_]+)|import\.meta\.env\.([A-Z][A-Z0-9_]+)|"([A-Z][A-Z0-9]*_[A-Z0-9_]{2,})")""")
CODE = (".rs", ".ts", ".tsx", ".js", ".jsx", ".vue", ".py", ".go")


def component_facts(c, names):
    files = under(c["path"]) if c["path"] != "." else FILES
    # A nested member is its own component: leave its files out.
    others = [o for o in names.values() if o != c["path"] and o.startswith(c["path"].rstrip("/") + "/")]
    files = [f for f in files if not any(f.startswith(o + "/") for o in others)]
    code = [f for f in files if f.endswith(CODE) and "/node_modules/" not in f]
    items, routes, envs = [], [], {}
    for f in code:
        text = read(f)
        rel = f[len(c["path"]) + 1:] if c["path"] != "." else f
        pattern = ITEM if f.endswith(".rs") else TS_ITEM
        for m in pattern.finditer(text):
            items.append(f"{rel} `{m.group(1)} {m.group(2)}`")
        for m in ROUTE.finditer(text):
            routes.append(f"{rel}: {' '.join(m.group(1).split())[:160]}")
        for m in ENV.finditer(text):
            name = next(g for g in m.groups() if g)
            envs.setdefault(name, rel)
    internal = sorted(n for n in c["deps"] if n in names and names[n] != c["path"])
    external = sorted(n for n in c["deps"] if n not in names)
    lines = [
        f"# {c['name']} (`{c['path']}`)",
        "",
        f"- kind: {c['kind']}" + (" (test only)" if c["test_only"] else ""),
        f"- description: {c['description'] or '(none in the manifest)'}",
        f"- depends on these components: {', '.join(f'{n} (`{names[n]}`)' for n in internal) or 'none'}",
        f"- external dependencies ({len(external)}): {', '.join(external[:60])}{' …' if len(external) > 60 else ''}",
    ]
    if c.get("scripts"):
        lines.append("- package scripts: " + ", ".join(f"`{k}`" for k in c["scripts"]))
    readme = next((f for f in files if Path(f).name.lower() == "readme.md"), None)
    lines += ["", f"## Files ({len(files)})", ""]
    lines += [f"- {f}" for f in files[:MAX_FILES]]
    if len(files) > MAX_FILES:
        lines.append(f"- … {len(files) - MAX_FILES} more")
    lines += ["", f"## Public items ({len(items)})", ""]
    lines += [f"- {i}" for i in items[:MAX_ITEMS]] or ["- none found"]
    if len(items) > MAX_ITEMS:
        lines.append(f"- … {len(items) - MAX_ITEMS} more")
    lines += ["", "## HTTP routes found", ""]
    lines += [f"- {r}" for r in routes[:MAX_ITEMS]] or ["- none found"]
    lines += ["", "## Environment variables and constants named like them", ""]
    lines += [f"- `{k}` ({v})" for k, v in sorted(envs.items())[:MAX_ITEMS]] or ["- none found"]
    if readme:
        lines += ["", f"## {readme} (start)", "", read(readme, 3000)]
    return "\n".join(lines) + "\n"


# ---------- repository ----------

def repo_facts(comps):
    lines = ["# Repository facts", ""]
    lines += ["## Components", "", "| id | path | kind | name | test only |", "|---|---|---|---|---|"]
    lines += [f"| {c['id']} | `{c['path']}` | {c['kind']} | {c['name']} | {'yes' if c['test_only'] else ''} |" for c in comps]
    lines += ["", "Each one has `components/<id>.md` next to this file.", ""]

    top = sorted({f.split("/")[0] for f in FILES})
    lines += ["## Top-level entries", "", ", ".join(f"`{t}`" for t in top), ""]

    wf = [f for f in FILES if re.match(r"\.(github|forgejo|gitea)/workflows/[^/]+\.ya?ml$", f)] + [f for f in FILES if f == ".gitlab-ci.yml"]
    lines += [f"## CI workflows ({len(wf)})", ""]
    for f in wf:
        text = read(f)
        name = re.search(r"^name:\s*(.+)$", text, re.M)
        on = re.search(r"^on:[ \t]*(.*(?:\n[ \t]+.*)*)", text, re.M)
        triggers = sorted(set(re.findall(r"^[ \t]{2}([a-z_]+):", on.group(1), re.M))) if on else []
        if on and not triggers:
            triggers = [t.strip(" []") for t in on.group(1).split(",") if t.strip(" []")]
        tasks = sorted(set(t.rstrip(":") for t in re.findall(r"\btask\s+([a-z][\w:\-]*)", text)))
        uses = sorted(set(re.findall(r"uses:\s*([\w\-./]+)@", text)))
        lines.append(f"- `{f}`: {name.group(1).strip() if name else ''} · on: {', '.join(triggers) or '?'}"
                     f" · tasks: {', '.join(tasks) or 'none'} · actions: {', '.join(uses[:8]) or 'none'}")
    lines.append("")

    lines += ["## Commit hooks", ""]
    if "cog.toml" in FILES:
        hooks = re.findall(r"^\[git_hooks\.([\w-]+)\]\s*\nscript\s*=\s*\"\"\"(.*?)\"\"\"", read("cog.toml"), re.M | re.S)
        for name, script in hooks:
            body = "; ".join(l.strip() for l in script.splitlines() if l.strip() and not l.startswith("#!"))
            lines.append(f"- cog.toml `{name}`: {body}")
    for f in [f for f in FILES if f.startswith((".hooks/", ".husky/", ".githooks/"))][:20]:
        lines.append(f"- `{f}`" + ((": runs " + ", ".join(sorted(set(re.findall(r"\btask\s+([a-z][\w:\-]*)", read(f)))))) if re.search(r"\btask\s", read(f)) else ""))
    if ".pre-commit-config.yaml" in FILES:
        lines.append("- `.pre-commit-config.yaml` (pre-commit)")
    lines.append("")

    if "mise.toml" in FILES or ".mise.toml" in FILES:
        text = read("mise.toml" if "mise.toml" in FILES else ".mise.toml")
        tools = re.search(r"^\[tools\]\s*\n(.*?)(?=^\[|\Z)", text, re.M | re.S)
        lines += ["## mise tools", "", "```toml", (tools.group(1).strip() if tools else "(no [tools])"), "```", ""]

    cf = [f for f in FILES if re.search(r"(^|/)(Containerfile|Dockerfile)(\.[^/]*)?$", f)]
    lines += [f"## Containerfiles ({len(cf)})", ""]
    for f in cf:
        froms = re.findall(r"^FROM\s+(.+)$", read(f), re.M | re.I)
        lines.append(f"- `{f}`: {len(froms)} stage(s): " + " → ".join(" ".join(x.split()) for x in froms))
    lines.append("")

    existing = sorted(f for f in FILES if f.startswith("docs/techdoc/"))
    lines += [f"## Existing docs/techdoc/ ({len(existing)} files)", ""]
    lines += [f"- `{f}`" for f in existing] or ["- none: everything is new"]
    for f in [f for f in existing if f.endswith("meta.json")]:
        lines += ["", f"`{f}`:", "```json", read(f, 4000).strip(), "```"]
    lines.append("")

    readme = next((f for f in ["README.md", "readme.md", "README"] if f in FILES), None)
    if readme:
        lines += [f"## {readme} (start)", "", read(readme, 4000), ""]
    return "\n".join(lines)


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: repo_facts.py <out dir>")
    out = ROOT / sys.argv[1]
    if (out / "components").is_dir():
        shutil.rmtree(out / "components")
    (out / "components").mkdir(parents=True, exist_ok=True)
    comps = cargo_components() + js_components()
    names = {c["name"]: c["path"] for c in comps}
    for c in comps:
        (out / "components" / f"{c['id']}.md").write_text(component_facts(c, names))
    (out / "components.json").write_text(json.dumps(
        [{k: c[k] for k in ("id", "path", "kind", "name", "description", "test_only")} | {"facts": f"components/{c['id']}.md"} for c in comps],
        indent=2) + "\n")
    (out / "repo.md").write_text(repo_facts(comps))
    logdir = os.environ.get("CAFFEINE_LOGDIR")
    if logdir and Path(logdir).is_dir():
        shutil.copytree(out, Path(logdir) / "facts", dirs_exist_ok=True)
    print(f"{len(comps)} component(s), facts in {sys.argv[1]}")


if __name__ == "__main__":
    main()
