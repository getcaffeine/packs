# caffeine packs

The official example packs of [caffeine](https://getcaffeine.dev), an agent factory: pipelines of scripts and AI agents over your repositories, folders or MCP tools. Each folder here is one pack: a pipeline with its prompts, checks, skills and personas.

They hold no personal data. What is yours (target names, URLs, descriptions) goes in your own `workspace.yaml`.

| Pack | What it does | Shows |
|---|---|---|
| [adr-panel](adr-panel) | Writes an architecture decision record for one question, as a pull request | `panel:` with three personas (own model, focus, weight), `vars.panel_score` in `if:`, a review step |
| [distill](distill) | Turns the remarks that come back (your feedback, rejects, review issues) into lint rules, tests and scripts, as a pull request | `caffeine gate remarks`, a script as `verify:` that proves each control (passes now, fails with the defect put back), a review by another model, the proof in the pull request's body |
| [issue-triage](issue-triage) | Proposes labels and a first answer for each new GitHub issue, posts them once you approve | a trigger (`caffeine-event`, `triggers.yaml` with a CEL `filter`), `.agent/EVENT.json` read with `jq`, `event.kind` in `if:`, untrusted text kept out of commands, an apply script bound to the target's repository |
| [mail-triage](mail-triage) | Sorts new emails and drafts replies through your claude.ai Gmail connector; never sends | `claude_connectors`, read-only proposing step, `actions.allowed`, apply with an agent |
| [maintenance-rust](maintenance-rust) | Dependency and security updates of a Rust web app, as a pull request | `gate cargo`, smoke test before/after, `cheap` role with `smart` fallback, `caffeine pr`, an optional `sandbox:` with its `Containerfile` |
| [observability](observability) | Turns Sentry, Datadog, Grafana and Cloudflare alerts into a failing test, a fix and a pull request; alerts it cannot act on stop for free. Its pipeline is named `crash-fix` | webhook triggers with each vendor's `auth:`, sample bodies in `events/`, exit 78 as a gate, a `verify:` that proves the test fails before the fix and passes after, `.agent/ASK.md` when it cannot reproduce |
| [pr-loop](pr-loop) | Answers a review or fixes the failing checks of a pull request, on its own branch | `github.review` and `github.checks` triggers, `max_rounds`, `--event-branch`, failing jobs' logs read by a script, `.agent/REPORT.md` as a comment |
| [site-care](site-care) | Proposes wording fixes for a small site, applies only what you approve | gate, smoke test, proposal, a pack-local skill, inbox, `approve`, a script as apply step |
| [techdoc](techdoc) | Writes or updates `docs/techdoc/` from the code, as a pull request. **Needs a skill that is not in this repository**, see [below](#techdoc-needs-a-skill) | an external skill, scripts for what needs no judgment, a plan then one agent per group of components (`foreach` over `vars`), `{{skill.NAME}}` in `verify`, a review step with `fix:` |

## Install one

You need caffeine 1.7.0 or later, 1.8.0 for `pr-loop` ([Getting started](https://doc.getcaffeine.dev/docs/getting-started)) and a home made by `caffeine init`.

```bash
caffeine pack add https://github.com/getcaffeine/packs --subdir site-care
```

caffeine shows what the pack can do (commands, tools, network, scripts) and asks before it installs anything. A pack runs with your tools, files and accounts: read it first.

`caffeine doctor` then says whether its pipeline loads, and `caffeine pack update site-care` fetches a newer version. To change a pipeline, copy it into your home, where yours wins over the pack's. See [Packs](https://doc.getcaffeine.dev/docs/packs).

## Declare a target

In `~/.caffeine/workspace.yaml`, list the pipeline on a target and give it the `context` it needs:

```yaml
targets:
  - name: my-site
    git: git@github.com:owner/my-site.git
    pipelines: [site-care]
    context:
      product_desc: "the website of a small bakery"
      smoke_start: "python3 -m http.server 18731 --bind 127.0.0.1"
      smoke_url: "http://127.0.0.1:18731"
      smoke_routes: "/ /about.html"
```

Check that everything loads, without calling a model:

```bash
caffeine doctor
caffeine graph site-care
```

Then try it in dry run. The agents do run, and cost what they cost, but nothing is committed or pushed and no pull request is opened:

```bash
caffeine run site-care my-site -n
```

| Pipeline | Target | `context` keys | Model roles |
|---|---|---|---|
| `adr-panel` | git | `question` | `cheap`, `mid`, `smart` |
| `distill` | git | `check_cmd` | `mid`, `smart` |
| `issue-triage` | any | `github_repo` | `cheap` |
| `mail-triage` | neither `git` nor `dir` | none | `cheap` |
| `maintenance-rust` | git | `product_desc`, `smoke_start`, `smoke_url`, `smoke_routes` | `cheap`, `smart` |
| `crash-fix` (pack `observability`) | git | `check_cmd` | `mid`, `smart` |
| `pr-loop` | git | `check_cmd` | `smart` |
| `site-care` | git | `product_desc`, `smoke_start`, `smoke_url`, `smoke_routes` | `cheap` |
| `techdoc` | git | none required (optional `check_*` keys) | `cheap`, `mid` |

The comment at the top of each pipeline file explains its keys, with examples.

## Model roles

Pipelines name a role, never a provider. `cheap`, `mid` and `smart` are in the `config.yaml` that `caffeine init` writes; map them to the models you use:

```yaml
models:
  cheap: { runner: claude, model: haiku }
  mid:   { runner: claude, model: sonnet }
  smart: { runner: claude, model: opus }
```

See [Configuration](https://doc.getcaffeine.dev/docs/configuration).

## Triggers

`issue-triage`, `observability` and `pr-loop` ship a `triggers.yaml` for `caffeine-event`. A pack never installs configuration, so copy it yourself, or merge it into yours, then set your own repository and target names:

```bash
cp ~/.caffeine/packs/issue-triage/triggers.yaml ~/.caffeine/triggers.yaml
```

See [Automation](https://doc.getcaffeine.dev/docs/automation) and the [observability README](observability/README.md).

## techdoc needs a skill

`techdoc` loads a skill named `team-techdoc`, which this repository does not ship. Its pipeline does not load until that skill is found, either in `~/.caffeine/skills/team-techdoc/` or through the resolver set by `skills.resolver` in `config.yaml`. The pipeline expects the skill to hold `SKILL.md`, `page-templates.md`, `diagrams.md`, `checks.md` and `scripts/techdoc.py` (`check` and `merge` commands). Without it, read this pack as an example.

## License

[MIT](LICENSE), for the packs in this repository. caffeine itself is not covered by it.
