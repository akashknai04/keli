#!/usr/bin/env bash
# One-time: publish this repo so the leaderboard can see it.
# Run from inside the repo, signed in as github.com/akashknai04.
set -euo pipefail
REPO_NAME="${1:-keli}"
if ! git remote get-url origin >/dev/null 2>&1; then
  gh repo create "$REPO_NAME" --public --source=. --remote=origin --push
else
  git push -u origin HEAD
fi
git remote get-url origin
