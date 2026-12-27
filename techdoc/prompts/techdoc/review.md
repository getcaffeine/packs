These are technical docs for the people who maintain the project, generated in `docs/techdoc/`.

Check every claim against the code you can read:

- a route, symbol, file path, env var, config key, table or task that does not exist in the code is **blocking**;
- a Mermaid diagram that contradicts the code (a call that does not happen, a missing component) is **blocking**;
- a maintenance row graded ✅ while its own text says the check failed or was not found is **blocking**;
- a maintenance row reports what a check command printed. Check it against that command's output in `.agent/checks/` (`INDEX.md`, then `<name>.txt`), not against your own reading of the code: a tool's finding quoted as the tool's finding is correct even if you think the tool is wrong (say so as **minor** if you want). Only a row that misquotes or invents output is **blocking**;
- a code reference with a line number, an `.mdx` file, or a `# ` title in a page body is **minor**;
- a component of the code with no page is **minor**.

Read `.agent/facts/repo.md` and `.agent/plan.json` first: they summarise the repository and the components, and save you searches. Batch your searches: several Grep / Read calls per turn.

Do not judge the writing style.
