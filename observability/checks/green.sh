#!/bin/sh
# verify of 03-fix: the locked test now passes, the repository's own checks pass, and the fix is
# in the code, not in the test.
# $1: the target's check_cmd (workspace.yaml), never text from the alert.
set -eu
fail() { echo "$*"; exit 1; }
test -s .agent/red.lock || fail "no locked test: 02-reproduce did not pass"
{ cksum .agent/TEST_CMD; xargs cksum < .agent/TEST_FILES; } | diff -q - .agent/red.lock >/dev/null \
  || fail "the test or its command changed since it was reproduced: fix the code, not the test"
fixed=$(git status --porcelain --untracked-files=all | cut -c4- | grep -v '^\.agent/' | grep -vxF -f .agent/TEST_FILES || :)
[ -n "$fixed" ] || fail "nothing changed but the test: there is no fix"
sh .agent/TEST_CMD > .agent/green.log 2>&1 || { tail -n 30 .agent/green.log; fail "the new test still fails"; }
sh -c "$1" || fail "the repository's checks fail (check_cmd)"
{
  echo "## The fix"
  echo
  echo "After the fix, \`$(head -n 1 .agent/TEST_CMD)\` passes, and so does \`$1\`."
  echo
  echo "Changed: $(echo "$fixed" | tr '\n' ' ')"
} > .agent/GREEN.md
echo "the new test passes, the checks pass"
