#!/bin/sh
# Posts the approved actions of .agent/ACTIONS.json on the issue, with gh.
# $1: the repository from the target's context. The proposal never chooses it.
set -eu
repo="$1"
n=$(jq '.actions | length' .agent/ACTIONS.json)
i=0
while [ "$i" -lt "$n" ]; do
  a=$(jq -c ".actions[$i]" .agent/ACTIONS.json)
  kind=$(printf '%s' "$a" | jq -r .kind)
  number=$(printf '%s' "$a" | jq -r .data.number)
  case "$number" in ''|*[!0-9]*) echo "action $i: not an issue number: $number" >&2; exit 1 ;; esac
  case "$kind" in
    label)
      label=$(printf '%s' "$a" | jq -r .data.label)
      gh issue edit "$number" -R "$repo" --add-label "$label" ;;
    comment)
      printf '%s' "$a" | jq -r .data.body > .agent/comment.md
      gh issue comment "$number" -R "$repo" --body-file .agent/comment.md ;;
    *) echo "action $i: unknown kind $kind" >&2; exit 1 ;;
  esac
  i=$((i + 1))
done
