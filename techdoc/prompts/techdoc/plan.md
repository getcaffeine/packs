Plan the technical docs of {{target}} for the `team-techdoc` skill loaded in your instructions: decide the components, their page names, and which pages this run regenerates. Do not write any page: other steps do, one agent per group (the part of the page name before `/`).

You run unattended: nobody answers. Take the skill's defaults and note your choices.

Read these, which the pipeline prepared, before anything else (in one turn, all at once):
- `.agent/facts/repo.md` and `.agent/facts/components.json`: every workspace member and package, with a facts file each;
- `.agent/checks/git.txt`: `HEAD`, the previous `techdoc_commit`, and the files changed since.

Only open other files when the facts leave a real doubt. Do several reads per turn, never one at a time.

Decide, following "1. Discover" of the skill:
1. The components: one per deployable, crate or package with its own interface. Test-only crates, fuzz and perf workspaces and the user-docs site get no page (say so in `notes`). Group them into subfolders the way the code is organised (`server/api`, `agent/pki`): each group is written by one agent, so keep groups of related components, with no more than about 12 pages each. The page name is the component's directory in kebab-case (`libs/server/crd_runtime` → `crd-runtime`).
2. Stability: when `docs/techdoc/components/` already has a page for a component (see "Existing docs/techdoc/" in `repo.md`), keep that exact page path. An existing page with no component left is `orphaned`.
3. What to regenerate: everything when there is no usable `techdoc_commit`; otherwise only the components with a file among the changed files.

Write `.agent/plan.json`:

```json
{
  "components": [
    {"page": "server/api", "title": "API", "paths": ["libs/server/api"], "facts": ["components/libs-server-api.md"],
     "depends_on": ["server/common"], "regenerate": true, "summary": "<one line: what it does>"}
  ],
  "orphaned": [],
  "notes": "<judgment calls: components grouped or left out, and why>"
}
```

`paths` are folders that exist; `facts` are file names relative to `.agent/facts/`; `depends_on` uses page names. Then append one line to `.agent/vars`: `pages=` followed by the pages to regenerate, comma-separated, in the same order (empty after `=` when nothing needs regenerating).
