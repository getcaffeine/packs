#!/bin/sh
# verify of 02-reproduce: the new test fails on the code as it is. Then the test and its command
# are locked: the fix must make this test pass, not change it.
set -eu
fail() { echo "$*"; exit 1; }
test -s .agent/TEST_CMD || fail "write the one command that runs the new test in .agent/TEST_CMD"
test -s .agent/TEST_FILES || fail "list the new test file(s), one a line, in .agent/TEST_FILES"
while IFS= read -r f; do
  case "$f" in
    ''|/*|*..*|*[!A-Za-z0-9._/-]*) fail "not a plain path in the repository: $f" ;;
  esac
  test -f "$f" || fail "$f is listed in .agent/TEST_FILES and does not exist"
  if git ls-files --error-unmatch -- "$f" >/dev/null 2>&1; then
    fail "$f already existed: put the test in a new file, so that the fix cannot change it"
  fi
done < .agent/TEST_FILES

# Only the test changed so far: what fails is the code of the alert.
other=$(git status --porcelain --untracked-files=all | cut -c4- | grep -v '^\.agent/' | grep -vxF -f .agent/TEST_FILES || :)
[ -z "$other" ] || fail "the reproduce step changed more than its test files: $other"

set +e
sh .agent/TEST_CMD > .agent/red.log 2>&1
code=$?
set -e
case "$code" in
  0) fail "the new test passes on the code as it is: it does not reproduce the crash" ;;
  126|127) tail -n 20 .agent/red.log; fail "the test command does not run (exit $code)" ;;
esac

{ cksum .agent/TEST_CMD; xargs cksum < .agent/TEST_FILES; } > .agent/red.lock
{
  echo "## The crash, reproduced"
  echo
  echo "Before the fix, \`$(head -n 1 .agent/TEST_CMD)\` fails (exit $code):"
  echo
  echo '```'
  tail -n 30 .agent/red.log
  echo '```'
} > .agent/RED.md
echo "the new test fails (exit $code): reproduced"
