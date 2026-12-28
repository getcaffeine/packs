#!/bin/sh
# 01-logs: the end of each failing job's log, in .agent/CHECKS.log. A check that is not a GitHub
# Actions job has none here: the agent has its name, title and summary in .agent/EVENT.json.
set -eu
ev="${CAFFEINE_EVENT:-.agent/EVENT.json}"
repo=$(jq -r .repo "$ev")
: > .agent/CHECKS.log
# The ids are numbers, or they are not used.
for id in $(jq -r '.checks[].id | numbers' "$ev" | head -10); do
  {
    echo "== job $id"
    gh run view --job "$id" -R "$repo" --log-failed 2>&1 | tail -n 200 | tail -c 20000
    echo
  } >> .agent/CHECKS.log
done
echo "$(grep -c '^== job' .agent/CHECKS.log || :) failing job(s)"
