Finish the technical docs of {{target}} in `docs/techdoc/`, following the `team-techdoc` skill loaded in your instructions. `<skill>` in it is the folder its heading gives. The component pages are already written, one agent per group; you write the rest and validate.

You run unattended: nobody answers. Keep turns few: read several files in one turn.

Read first, in one turn: `.agent/plan.json`, `.agent/facts/repo.md`, `.agent/checks/git.txt`, `.agent/checks/INDEX.md`, every `.agent/techdoc/notes/*.md`, `<skill>/page-templates.md`, `<skill>/diagrams.md` and `<skill>/checks.md`. Read the component pages only for what the overview needs (their summary and interfaces).

Then, as the skill describes:
1. `index.md`: the overview and its architecture diagram. The diagram shows the system as it runs: the deployables, who calls whom on the main data path (clients, server, external services, clusters), at most about 15 nodes; libraries fold into the binary that uses them. It is not a crate dependency graph. The stack table names the real frameworks and versions from the manifests. Describe each component as its own code describes itself (its crate or package docs, its README), not from its name. Its frontmatter `techdoc_commit` is the `HEAD` in `git.txt`.
2. `getting-started.md`.
3. `maintenance.md`: exactly one row per `###` entry of `checks.md`, in its order. When the pipeline ran several commands for one entry (two test tasks, three Containerfiles), they go in the same row. Grade with `checks.md`'s own rules, literally: a scan that reports any finding, even LOW, is ⚠️ not ✅; a required task that does not exist is ❌; a runtime-critical dependency a major version behind is ❌. The pipeline already ran the commands from the project root: grade from `.agent/checks/INDEX.md` and the `<name>.txt` next to it (do not run them again), quoting what they printed, plus your reading of the files for the inspection parts (CI/CD, automated review, commit hooks: `repo.md` summarises them). A check with no result there: "not run by the pipeline". Quote a check's output from its `<name>.txt` (the `first error line:` header or the output), never from `INDEX.md` alone. Tests: give the run, passed, failed **and skipped** counts, and name why tests were skipped; skipped tests are never "nothing missing". Files a check changed were put back: name them.
4. Orphaned pages from the plan: add the `#orphaned` block with `merge --partial`. Never delete a page.
5. Every folder's `meta.json`: keep the user's entries, add new pages, drop pages that are gone.
6. For a page that already exists, write the new version to `.agent/techdoc/` and `merge` it, as the skill says.
7. Run `python3 <skill>/scripts/techdoc.py check docs/techdoc` and fix what it reports until it passes.

A component page that is missing or that its note says was refused: do not write it yourself; list it in the report.

Write `.agent/REPORT.md`, the pull request body: one sentence on what changed in the docs, then the skill's `team-techdoc report` block, built from the plan, the notes and your own work. If no page changed, change no file: there will be no pull request.
