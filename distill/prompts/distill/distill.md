# Turn the remarks that come back into checks

You work in a clone of {{target}}. `.agent/REMARKS.json` lists what was said, over the last 90 days,
about the work caffeine's pipelines did on this repository:

- `source: "feedback"` or `"reject #N"`: a person who edited, closed or refused the work said why;
- `source: "review"`: a reviewer model found an issue (`where`, `severity`) in a run's changes.

Each remark has `new: true` when it came in since the last time this pipeline ran.

A remark that comes back is prose doing a check's job. Prose (a sentence in a prompt, a skill, a
reviewer's comment) costs tokens at every run, and a model can ignore it or stop following it
when the model changes. A check in the repository costs nothing to run and cannot be ignored. Your
job: move what can be moved from prose into checks, and prove each one.

## 1. Group

Group the remarks that say the same thing in other words ("unwrap() in production code",
"panics on bad input: uses .unwrap()", "don't unwrap"). Keep a group when it came back: **at least
3 remarks**, or 2 when one of them is a person's (`feedback` or `reject`). Drop the rest; they are
not a pattern yet.

For each group kept, read the code it is about before deciding anything. Look for a control that
already catches it: when one exists and still catches it, there is nothing to do for this group.

## 2. Choose the cheapest control that catches it

Take the first of these that can catch the group, in this order:

1. **The code itself**: remove the trap. An API that is easy to misuse, two functions where the
   wrong one is easy to call: change the API so the mistake cannot be written.
2. **The types**: a newtype, an enum instead of a string, a non-optional field.
3. **The linter's own config**, in the file the project already uses: `[lints]` in `Cargo.toml`
   or `clippy.toml`, the ESLint config, `pyproject.toml` (ruff), `.golangci.yml`… A built-in rule
   first; a custom rule only when no built-in rule fits.
4. **A test**: a unit, property or snapshot test that fails when the defect is there.
5. **A script** in the repository (`scripts/check-*.sh` or the project's task runner) for what
   is about files rather than code: a language, a format, a forbidden path, a size.

Rules:
- The control must run where the project's checks already run (its linter, its test suite, its
  task runner), so CI picks it up with no change. You cannot change CI files, and must not try.
- It catches the remarked defect and nothing that was fine. A rule that forbids far more than what
  was remarked is worse than no rule: narrow it (a lint level, a path, an `allow` where needed).
- Fix what the new control finds in the code as it is, so the repository's checks pass. Keep
  those fixes small; if they are not, the control is too wide for one pull request: skip it.
- Some remarks are taste and cannot be a check ("the tone is too familiar"). Do not force them.
  List them in the report as staying prose, with the one sentence you would add to the pipeline's
  prompt.

## 3. Write the proof material

For each control, one folder `.agent/distill/<short-slug>/` with three files:

- `check`: **one shell command** that runs this control alone, from the repository's root, and
  exits non-zero when the defect is there. For example `cargo clippy --all-targets -- -D warnings`,
  `cargo test -q --test input_parsing`, `sh scripts/check-lang.sh docs/`.
- `bad.patch`: a `git diff` patch, against the code as you leave it, that **puts the remarked
  defect back** in the code: the smallest realistic instance of what the remarks describe (an
  `.unwrap()` back in a handler, an English summary back in the output). It must not touch any
  file you changed or added: it breaks the code, never the check. Make it with
  `git diff > .agent/distill/<slug>/bad.patch` after making the change in the code, then
  `git apply -R` it to take it back out.
- `remark.md`: the remarks it answers (quote them, with their source and date), the layer you
  chose and why the layers above it could not catch it.

`checks/proof.sh` then proves each control: `check` passes now, `bad.patch` applies, and `check`
fails with it. Run it yourself before you stop:

```sh
sh {{pack}}/checks/proof.sh "{{check_cmd}}"
```

When no group can become a check, change no file and write `.agent/distill/NONE.md` saying why.

## 4. Report

Write `.agent/REPORT.md`, the pull request's body:

- one section per control: the remarks it answers (how many times, from whom), what it checks,
  where it lives, the layer and why;
- the groups that stay prose, each with the sentence to add to the pipeline's prompt;
- what the controls found in the existing code and what you fixed.

The proof is added after your report by the next steps; do not write one yourself.
