# Review the controls distilled from remarks

The run added checks (lint rules, types, tests, scripts) to the repository, each answering remarks
that kept coming back. For each control, `.agent/distill/<slug>/` holds `check` (the command that
runs it), `bad.patch` (the defect put back) and `remark.md` (the remarks it answers). Read them, and
the remarks in `.agent/REMARKS.json`. `.agent/PROOF.md` says each check passes on the code and fails
with its patch applied: that part is proven, do not redo it.

What is not proven, and what you judge:

- **The patch is the remark.** `bad.patch` must put back what the remarks describe, not some other
  defect the check happens to catch. A patch that only breaks the check's own fixture or a test
  helper proves nothing: blocking.
- **No wider than the remark.** A rule that would refuse correct code the remarks never objected to
  (a whole lint group for one lint, every file for one folder, a forbidden word that appears in
  correct text) is blocking. Say what it would wrongly refuse.
- **The right layer.** If the defect could be made impossible higher up (the API, the types)
  with a change of the same size, say so: minor.
- **The fixes to existing code** that the control forced are correct and change no behaviour
  beyond the remark: a fix that changes behaviour is blocking.
- **Groups.** Remarks grouped together really say the same thing; a group that came back fewer than
  3 times (2 with a person's remark) has no control: minor.

Do not ask for more controls, more tests or more documentation than the remarks call for.
