#!/bin/sh
# Proves each control the distill step wrote, one folder each in .agent/distill/<slug>/:
#   check      one shell command that runs this control alone
#   bad.patch  a patch that puts the remarked defect back into the code
#   remark.md  the remarks it answers
#
# A control is proven when:
#   1. its check passes on the code as it is;
#   2. its patch touches none of the files this run changed or added (it breaks the code, never
#      the check, its fixture or its config);
#   3. the patch applies, and the check then fails.
# The patch is always taken back out. Then the repository's own checks ($1, the target's
# check_cmd) must pass on the whole. No folder at all is fine only with .agent/distill/NONE.md.
#
# Writes .agent/PROOF.md. Usage: sh proof.sh "<repository checks>"
set -u
dir=.agent/distill
out=.agent/PROOF.md
applied=""
fail() { echo "proof: $*" >&2; exit 1; }
# Whatever happens, the code is left without the defect.
trap '[ -n "$applied" ] && git apply -R "$applied"' EXIT

[ -d "$dir" ] || fail "no $dir/: write one folder per control, or $dir/NONE.md when no remark can become a check"
# What this run changed or added, .agent/ aside: the controls and their fixes.
changed=$(git status --porcelain --untracked-files=all | sed 's/^...//; s/.* -> //' | grep -v '^\.agent/')

printf '## Proof\n\nEach check passes on this branch, and fails once its patch puts the remarked defect back.\n\n' > "$out"
n=0
for c in "$dir"/*/; do
  [ -d "$c" ] || continue
  slug=$(basename "$c")
  for f in check bad.patch remark.md; do
    [ -s "$c$f" ] || fail "$slug: $c$f is missing or empty"
  done
  check=$(cat "${c}check")
  sh -c "$check" > "${c}pass.log" 2>&1 || fail "$slug: \`$check\` fails on the code as it is (${c}pass.log)"
  for p in $(git apply --numstat "${c}bad.patch" | cut -f3); do
    if printf '%s\n' "$changed" | grep -qxF "$p"; then
      fail "$slug: bad.patch touches $p, which this run changed: it must put the defect back in the code, not break the check"
    fi
  done
  git apply "${c}bad.patch" || fail "$slug: bad.patch does not apply to the code as it is"
  applied="${c}bad.patch"
  if sh -c "$check" > "${c}fail.log" 2>&1; then
    fail "$slug: \`$check\` still passes with the defect back: it does not catch it"
  fi
  git apply -R "$applied" || fail "$slug: bad.patch could not be taken back out"
  applied=""
  printf -- '- **%s**: `%s` passes, and fails with the defect back.\n' "$slug" "$check" >> "$out"
  n=$((n + 1))
done

if [ "$n" -eq 0 ]; then
  [ -s "$dir/NONE.md" ] || fail "no control in $dir/ and no $dir/NONE.md saying why"
  [ -z "$changed" ] || fail "no control, yet the run changed: $changed"
  printf 'No control: see the report.\n' >> "$out"
  echo "proof: no control ($dir/NONE.md)"
  exit 0
fi
if [ -n "${1:-}" ]; then
  sh -c "$1" > "$dir/repo-checks.log" 2>&1 || fail "the repository's checks fail with the controls in: \`$1\` ($dir/repo-checks.log)"
  printf -- '- The repository'\''s checks pass with every control in: `%s`.\n' "$1" >> "$out"
fi
echo "proof: $n control(s) proven"
