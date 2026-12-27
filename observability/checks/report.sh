#!/bin/sh
# 98-report: the pull request's body. The agent's explanation, then the proof the scripts wrote.
set -eu
{
  test -s .agent/REPORT.md && cat .agent/REPORT.md && echo
  sed -n '1,/^## What the alert says/p' .agent/INCIDENT.md | sed '$d'
  cat .agent/RED.md; echo
  cat .agent/GREEN.md
} > .agent/REPORT.next
mv .agent/REPORT.next .agent/REPORT.md
