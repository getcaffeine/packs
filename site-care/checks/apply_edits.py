import json, pathlib, sys
root = pathlib.Path.cwd().resolve()
acts = json.loads(pathlib.Path(".agent/ACTIONS.json").read_text())["actions"]
for a in acts:
    d = a["data"]; p = pathlib.Path(d["file"])
    full = p.resolve()                       # follows symlinks and ..
    if not full.is_relative_to(root) or ".git" in str(full.relative_to(root)).lower().split("/"):  # .GIT too: macOS ignores case
        sys.exit(f"{a['id']}: {p} is outside the repository")
    t = p.read_text()
    if d["find"] not in t:
        sys.exit(f"{a['id']}: text not found in {p}")
    p.write_text(t.replace(d["find"], d["replace"], 1)); print(f"{a['id']} applied to {p}")
