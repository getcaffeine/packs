The pages are in `docs/techdoc/`, written earlier in this run with the `team-techdoc` skill loaded in your instructions (`<skill>` is the folder its heading gives). Edit them in place with `Edit`: keep the frontmatter, the skill's markers and everything the issues do not name.

You run unattended: nobody answers. Keep turns few: read the page and the sources of all issues in one turn.

Sources, by kind of issue:
- a maintenance row: the check's record, `.agent/checks/<name>.txt` (its `first error line:` header and its output), and `.agent/checks/INDEX.md` for which commands ran. Quote what the command printed; grade with `<skill>/checks.md`'s rules;
- a route, symbol, path, env var or config key: the code, then `.agent/facts/repo.md`;
- a diagram: the code it draws.

When you are done, run `python3 <skill>/scripts/techdoc.py check docs/techdoc` and fix what it reports.
