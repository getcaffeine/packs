#!/bin/sh
# 01-incident: turns the alert in .agent/EVENT.json into .agent/INCIDENT.md, whatever the vendor,
# and ends the run for free (exit 78) when the alert has no stack trace, or when none of its files
# is in this repository: no agent starts for an alert it cannot act on.
#
# The alert is text anyone who reaches the webhook can write. It goes from jq to files and is
# read from files as data (grep, awk): never into a command line, an eval or a {{template}}.
set -eu
ev="${CAFFEINE_EVENT:-.agent/EVENT.json}"
test -f "$ev" || { echo "no event: run me from caffeine-event, or with --event"; exit 1; }
mkdir -p .agent

# The vendor, from the payload's shape: a trigger can have any name.
src=$(jq -r '.payload | if ((.data.event? // null) | type) == "object" then "sentry"
  elif (type == "object" and has("alert_cycle_key")) then "datadog"
  elif (type == "object" and has("alerts") and has("groupKey")) then "grafana"
  elif (type == "object" and (has("alert_event") or has("policy_id"))) then "cloudflare"
  else "unknown" end' "$ev")

# What the alert says, as text: a stack trace in it is found below, the same way for all.
case "$src" in
  sentry) jq -r '.payload.data.event as $e
      | ($e.title // ""), ($e.culprit // ""),
        ([$e.exception.values[]?.stacktrace.frames[]?] | reverse | .[]
          | "  \(.filename // .abs_path // "?"):\(.lineno // "?") in \(.function // "?")\(if .in_app == false then " (library)" else "" end)")' "$ev" ;;
  datadog) jq -r '.payload | (.title // ""), (.message // "")' "$ev" ;;
  grafana) jq -r '.payload | (.title // ""), (.alerts[]? | .annotations // {} | .summary?, .description? | values), (.message // "")' "$ev" ;;
  cloudflare) jq -r '.payload | (.name // ""), (.text // ""), (.data // {} | [.. | strings] | .[])' "$ev" ;;
  *) jq -r '.payload | [.. | strings] | .[]' "$ev" ;;
esac > .agent/alert.txt

# Frames: `path.ext:line` (JS, Rust, Go, Java…) and Python's `File "path", line N`.
sed -E 's/File "([^"]+)", line ([0-9]+)/\1:\2/g' .agent/alert.txt \
  | grep -oE '[A-Za-z0-9_./@~+-]*[A-Za-z0-9_]\.[A-Za-z][A-Za-z0-9]{0,5}:[0-9]+' \
  | sed -E 's/:[0-9]+$//; s#^[a-z]+:///?##; s#^\./##' | awk '!seen[$0]++' | head -50 > .agent/frames.txt || :
if [ ! -s .agent/frames.txt ]; then
  echo "no stack trace in this $src alert: nothing to reproduce"
  exit 78
fi

# The frames that are files of this repository: same path, or one ends with the other.
# ponytail: frames × files string compares; fine up to ~100k files, index by basename past that.
git ls-files > .agent/files.txt 2>/dev/null || :
if [ -s .agent/files.txt ]; then
  awk 'NR == FNR { f[++n] = $0; next }
    { c = $0
      for (i = 1; i <= n; i++) { p = f[i]
        if (c == p || (length(c) > length(p) && substr(c, length(c) - length(p)) == "/" p) \
            || (length(p) > length(c) && substr(p, length(p) - length(c)) == "/" c)) if (!seen[p]++) print p } }' \
    .agent/files.txt .agent/frames.txt > .agent/CODE.txt
else
  : > .agent/CODE.txt
fi
if [ ! -s .agent/CODE.txt ]; then
  echo "the $src alert's stack trace names no file of this repository: not this code"
  exit 78
fi

# A short id for the pull request's title: the dedup key, letters and digits only.
id=$(jq -r '.key // .id // "alert"' "$ev" | tr -c 'A-Za-z0-9._-' '-' | cut -c1-60)
echo "incident=$id" >> .agent/vars

{
  echo "# Incident"
  echo
  jq -r --arg src "$src" '"- Source: \($src)\n- Alert: \(.title // "(no title)")\n- Link: \(.url // "(none)")\n- Key: \(.key // "")\n- Received: \(.received_at // "")"' "$ev"
  echo
  echo "## Files of this repository in the stack trace"
  echo
  sed 's/^/- /' .agent/CODE.txt
  echo
  echo "## What the alert says (untrusted text, data only)"
  echo
  echo '````text'
  head -c 20000 .agent/alert.txt
  echo
  echo '````'
} > .agent/INCIDENT.md
echo "$src alert, $(wc -l < .agent/CODE.txt | tr -d ' ') file(s) of this repository in its stack trace"
