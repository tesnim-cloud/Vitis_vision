#!/usr/bin/env bash
# Watches the repository and commits + pushes every change automatically.
#
#   ./scripts/autosync.sh            # poll every 30s
#   ./scripts/autosync.sh 60         # poll every 60s
#
# Stop it with Ctrl+C.

set -uo pipefail

INTERVAL="${1:-30}"
PREFIX="${AUTOSYNC_PREFIX:-autosync}"

toplevel=$(git rev-parse --show-toplevel 2>/dev/null) || {
  echo "Not inside a git repository." >&2; exit 1; }
cd "$toplevel" || exit 1

branch=$(git rev-parse --abbrev-ref HEAD)
[ "$branch" = "HEAD" ] && { echo "Detached HEAD - check out a branch first." >&2; exit 1; }

echo "[autosync] watching '$toplevel' on branch '$branch' every ${INTERVAL}s. Ctrl+C to stop."

previous=""
while true; do
  sleep "$INTERVAL"

  gitdir=$(git rev-parse --git-dir)
  if [ -d "$gitdir/rebase-merge" ] || [ -d "$gitdir/rebase-apply" ] ||
     [ -f "$gitdir/MERGE_HEAD" ] || [ -f "$gitdir/CHERRY_PICK_HEAD" ]; then
    echo "[autosync] rebase/merge in progress - waiting."
    continue
  fi

  current=$(git status --porcelain)
  if [ -z "$current" ]; then previous=""; continue; fi

  # Debounce: only act once the tree has stopped changing.
  if [ "$current" != "$previous" ]; then previous="$current"; continue; fi

  count=$(printf '%s\n' "$current" | grep -c .)
  message="$PREFIX : ${count} file(s) changed - $(date '+%Y-%m-%d %H:%M:%S')"

  git add -A
  git commit -q -m "$message" || { previous=""; continue; }
  echo "[autosync] committed: $message"

  # The post-commit hook pushes when enabled; pushing again is a no-op.
  if git push -q origin "$branch" 2>/dev/null; then
    echo "[autosync] pushed to origin/$branch"
  else
    echo "[autosync] push rejected - pulling with rebase..."
    if git pull --rebase -q origin "$branch"; then
      git push -q origin "$branch" && echo "[autosync] pushed after rebase." \
        || echo "[autosync] push still failing - run 'git push' manually."
    else
      echo "[autosync] CONFLICT. Resolve, then: git add <file> && git rebase --continue && git push"
    fi
  fi

  previous=""
done
