Write the technical documentation pages of one group of components of {{target}}, the `{{item}}` group, following the `team-techdoc` skill loaded in your instructions. `<skill>` in it is the folder its heading gives. Other steps write the other groups, the overview and the maintenance table: write only this group's pages to regenerate, and nothing else.

You run unattended: nobody answers. Keep turns few: read several files in one turn, and write each page in one `Write`.

1. In one turn, read `.agent/plan/{{item}}.json` (this group's components; only those with `"regenerate": true` are yours to write; `all_pages` is every page, for links), the facts files its components list under `.agent/facts/components/` (files, public items, routes, env vars, dependencies), `<skill>/page-templates.md` and `<skill>/diagrams.md`. The facts come from the code by pattern: true, but maybe incomplete.
2. For each component to regenerate, read the code you need to explain how it works: entry points, the main types, the request or data flow. Several files per turn. Every claim must come from code you read; never invent a route, symbol, env var or table, and write "not found in the code" rather than guess. Refer to code as a path plus a backticked symbol, never line numbers.
3. Write its page, `docs/techdoc/components/<page>.md`, as `page-templates.md` describes for a component page, with the Mermaid diagrams `diagrams.md` asks for.
   - **Length**: aim for 80 to 150 lines; a small library is shorter (a page of about a third of its code at most). The essentials a maintainer needs: what it does, its interfaces, what it calls, its config with defaults, its main flows. Not every item: the code and the facts list the rest.
   - **No padding**: one diagram per flow that matters; no class diagram that repeats a table; no diagram of external crates or packages.
   - **No hedging**: never write "not read" or "not confirmed". Read what the page needs, or leave it out. "Not found in the code" is only for something the template requires that really does not exist.
   - If the page does not exist: write it there.
   - If it exists: write the full new page to `.agent/techdoc/<page>.md`, then run `python3 <skill>/scripts/techdoc.py merge docs/techdoc/components/<page>.md .agent/techdoc/<page>.md`. Exit 2 means its markers are broken: leave the page as it is.
4. Write `.agent/techdoc/notes/{{item}}.md`: per page, "created", "updated" or "refused" (with the merge error), the `stale:` blocks merge printed, and anything you could not confirm.
