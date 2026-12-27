#!/usr/bin/env python3
"""The plan the 04-plan agent writes (.agent/plan.json, and `pages=` in .agent/vars), for the
next steps. Run from the project root.

  plan_tool.py check            validate the plan; exit 1 with the problems
  plan_tool.py split            write .agent/plan/<group>.json per group and `groups=` in
                                .agent/vars: the groups with at least one page to regenerate
  plan_tool.py written <group>  exit 1 unless every page of <group> to regenerate exists

A page is `<group>/<name>` or `<name>` (its group is then `root`), kebab-case, under
docs/techdoc/components/. `pages` lists exactly the components marked `regenerate`, in plan order.
Standard library only.
"""

import json
import re
import sys
from pathlib import Path

PLAN = Path(".agent/plan.json")
VARS = Path(".agent/vars")


def load():
    try:
        return json.loads(PLAN.read_text())
    except (OSError, ValueError) as e:
        sys.exit(f"{PLAN}: {e}")


def group_of(page):
    return page.split("/")[0] if "/" in page else "root"


def check(plan):
    problems = []
    comps = plan.get("components")
    if not isinstance(comps, list) or not comps:
        return ["`components` must be a non-empty list"]
    seen = set()
    for i, c in enumerate(comps):
        page = c.get("page", "") if isinstance(c, dict) else ""
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*(/[a-z0-9]+(-[a-z0-9]+)*)?", page) or page.startswith("root/"):
            problems.append(f"components[{i}].page `{page}`: kebab-case `<group>/<name>` or `<name>`")
        if page in seen:
            problems.append(f"page `{page}` is planned twice")
        seen.add(page)
        if not isinstance(c, dict):
            continue
        paths = c.get("paths")
        if not isinstance(paths, list) or not paths or not all(isinstance(p, str) and Path(p).exists() for p in paths):
            problems.append(f"`{page}`: `paths` must list folders that exist")
        for f in c.get("facts", []):
            if not Path(".agent/facts", f).is_file():
                problems.append(f"`{page}`: no facts file .agent/facts/{f}")
        if not isinstance(c.get("regenerate"), bool):
            problems.append(f"`{page}`: `regenerate` must be true or false")
    for o in plan.get("orphaned", []):
        if not Path("docs/techdoc/components", o + ".md").is_file():
            problems.append(f"orphaned `{o}`: no docs/techdoc/components/{o}.md")
    wanted = [c["page"] for c in comps if isinstance(c, dict) and c.get("regenerate") is True]
    line = next((l for l in VARS.read_text().splitlines() if l.startswith("pages=")), None) if VARS.is_file() else None
    if line is None:
        problems.append(".agent/vars has no `pages=` line")
    else:
        listed = [p for p in line[len("pages="):].split(",") if p.strip()]
        if listed != wanted:
            problems.append(f"`pages={','.join(listed)}` must list the components to regenerate, in order: {','.join(wanted)}")
    return problems


def split(plan):
    comps = plan["components"]
    groups = {}
    for c in comps:
        groups.setdefault(group_of(c["page"]), []).append(c)
    out = Path(".agent/plan")
    out.mkdir(parents=True, exist_ok=True)
    every = [{"page": c["page"], "title": c.get("title", ""), "summary": c.get("summary", "")} for c in comps]
    todo = []
    for g, cs in groups.items():
        (out / f"{g}.json").write_text(json.dumps({"group": g, "components": cs, "all_pages": every}, indent=2) + "\n")
        if any(c.get("regenerate") for c in cs):
            todo.append(g)
    lines = [l for l in VARS.read_text().splitlines() if not l.startswith("groups=")] if VARS.is_file() else []
    VARS.write_text("\n".join(lines + [f"groups={','.join(todo)}"]) + "\n")
    print(f"{len(groups)} group(s), {len(todo)} with pages to regenerate: {', '.join(todo) or 'none'}")


def written(plan, group):
    missing = [c["page"] for c in plan["components"]
               if group_of(c["page"]) == group and c.get("regenerate")
               and not (Path("docs/techdoc/components") / (c["page"] + ".md")).is_file()]
    if missing:
        sys.exit("pages not written: " + ", ".join(missing))
    print(f"group {group}: every page to regenerate is written")


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    plan = load()
    if cmd == "check":
        problems = check(plan)
        if problems:
            print("\n".join(problems))
            sys.exit(1)
        n = sum(1 for c in plan["components"] if c.get("regenerate"))
        print(f"plan: {len(plan['components'])} component(s), {n} to regenerate")
    elif cmd == "split":
        split(plan)
    elif cmd == "written" and len(sys.argv) == 3:
        written(plan, sys.argv[2])
    else:
        sys.exit("usage: plan_tool.py check | split | written <group>")


if __name__ == "__main__":
    main()
