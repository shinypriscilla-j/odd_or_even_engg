#!/usr/bin/env bash
# Bring one spec set from the product-management repo into the current branch
# with git subtree, so a task branch carries only the specs it needs.
#
# Usage: scripts/pull-specs.sh <api|ui> <unit-path> [pm-ref]
#   scripts/pull-specs.sh api AXW/C001/U001
#     -> PM repo AXW/C001/U001/api-specs/*  lands in  specs/api/*
#   scripts/pull-specs.sh ui  AXW/C001/U001
#     -> PM repo AXW/C001/U001/ui-specs/*   lands in  specs/ui/*
#
# First run on a branch does `git subtree add`; later runs do `git subtree merge`
# to pick up PM changes. Both use --squash, so only the spec files (one squash
# commit per pull) enter this repo, never the rest of the PM repo or its history.
#
# Env overrides:
#   PM_URL  PM repo to read from (default: https://github.com/shinypriscilla-j/even-and-odd-python.git)
set -euo pipefail

kind="${1:-}"
unit="${2:-}"
ref="${3:-main}"
pm_url="${PM_URL:-https://github.com/shinypriscilla-j/even-and-odd-python.git}"

case "$kind" in
  api|ui) ;;
  *) echo "Usage: $0 <api|ui> <unit-path> [pm-ref]" >&2; exit 1 ;;
esac
if [ -z "$unit" ]; then
  echo "Usage: $0 <api|ui> <unit-path> [pm-ref]   e.g. $0 $kind AXW/C001/U001" >&2
  exit 1
fi

cd "$(git rev-parse --show-toplevel)"

unit="${unit%/}"
src="$unit/$kind-specs"
dest="specs/$kind"
unit_id="${unit//\//-}"

if ! git diff-index --quiet HEAD --; then
  echo "Error: working tree has uncommitted changes. Commit or stash them first." >&2
  exit 1
fi

echo "Fetching $ref from $pm_url"
git fetch --quiet --no-tags "$pm_url" "$ref"
pm_commit="$(git rev-parse FETCH_HEAD)"

if ! git cat-file -e "$pm_commit:$src" 2>/dev/null; then
  echo "Error: $src not found in PM repo at $ref ($pm_commit)." >&2
  exit 1
fi

echo "Extracting $src"
# Wrap the PM folder's tree in a standalone commit (like `subtree split`, minus the
# PM history, which --squash drops anyway). Dates are pinned to the PM commit so the
# same PM version always yields the same commit id.
pm_date="$(git log -1 --format=%cI "$pm_commit")"
split="$(GIT_AUTHOR_NAME=pm-specs GIT_AUTHOR_EMAIL=pm-specs@localhost GIT_AUTHOR_DATE="$pm_date" \
         GIT_COMMITTER_NAME=pm-specs GIT_COMMITTER_EMAIL=pm-specs@localhost GIT_COMMITTER_DATE="$pm_date" \
         git commit-tree "$pm_commit:$src" -m "$src at PM $pm_commit")"

if [ -d "$dest" ]; then
  echo "Updating $dest"
  git subtree merge --prefix="$dest" --squash "$split" \
    -m "specs: update $kind specs from $unit_id (pm ${pm_commit:0:7})"
else
  echo "Adding $dest"
  git subtree add --prefix="$dest" --squash "$split" \
    -m "specs: add $kind specs from $unit_id (pm ${pm_commit:0:7})"
fi

echo "Done. $dest now matches $src at PM ${pm_commit:0:7}."
