#!/usr/bin/env bash
# One-time setup for auto-sync. Run once per clone:
#   bash scripts/setup-autosync.sh
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

# Use the tracked hooks directory, so the post-commit auto-push works.
git config core.hooksPath .githooks

# Always rebase when pulling: this is what stops "non-fast-forward" rejections.
git config pull.rebase true

# Remember how conflicts were resolved, so repeats resolve themselves.
git config rerere.enabled true

echo "[autosync] setup complete:"
echo "  core.hooksPath  = $(git config core.hooksPath)"
echo "  pull.rebase     = $(git config pull.rebase)"
echo "  rerere.enabled  = $(git config rerere.enabled)"
echo
echo "Every commit will now push to GitHub by itself."
