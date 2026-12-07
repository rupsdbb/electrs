#!/bin/bash
# Show what the two upstreams have that this repository has not taken in yet.
#
#   contrib/upstream-status.sh
#
# This repository does not carry the upstreams' history; contrib/upstream.env names the
# exact upstream commits its code is based on. The script fetches the upstreams into
# refs/upstream/* (nothing else in the clone changes) and prints:
#   - newer romanz/electrs releases than ROMANZ_BASE: v0.11.x ones are candidates to take in
#     (UPSTREAM.md says how); v0.12 and later are listed apart, since they need Bitcoin Core
#     31+ and replace the index the BLAKE2b support is written for;
#   - jasonsopko/electrs commits on JASON_BRANCH after JASON_BASE_COMMIT.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
# shellcheck source=contrib/upstream.env
. contrib/upstream.env

git fetch -q --no-tags "$ROMANZ_URL" '+refs/tags/v0.*:refs/upstream/romanz/tags/v0.*'
git fetch -q --no-tags "$JASON_URL" "+refs/heads/$JASON_BRANCH:refs/upstream/jasonsopko/$JASON_BRANCH"

[ "$(git rev-parse "refs/upstream/romanz/tags/$ROMANZ_BASE^{commit}")" = "$ROMANZ_BASE_COMMIT" ] \
  || { echo "romanz's $ROMANZ_BASE no longer points to $ROMANZ_BASE_COMMIT (re-tagged upstream?)" >&2; exit 1; }
echo "based on romanz/electrs $ROMANZ_BASE ($ROMANZ_BASE_COMMIT)"
newer=$(git for-each-ref --format='%(refname:strip=4)' 'refs/upstream/romanz/tags/' | sort -V \
  | awk -v b="$ROMANZ_BASE" 'f { print } $0 == b { f = 1 }')
if [ -z "$newer" ]; then
  echo "  no newer romanz release"
else
  while read -r t; do
    case $t in
      v0.11.*) echo "  newer romanz release: $t   (to take in: git diff $ROMANZ_BASE_COMMIT refs/upstream/romanz/tags/$t)" ;;
      *) echo "  newer romanz release: $t   (not taken in: needs Bitcoin Core 31+, new index)" ;;
    esac
  done <<<"$newer"
fi

echo
J=refs/upstream/jasonsopko/$JASON_BRANCH
git merge-base --is-ancestor "$JASON_BASE_COMMIT" "$J" \
  || { echo "jasonsopko/$JASON_BRANCH no longer contains $JASON_BASE_COMMIT (history rewritten upstream?)" >&2; exit 1; }
echo "based on jasonsopko/electrs $JASON_BRANCH up to ${JASON_BASE_COMMIT:0:7}"
missing=$(git log --reverse --format='  %h %ad %s' --date=short "$JASON_BASE_COMMIT..$J")
if [ -z "$missing" ]; then
  echo "  no newer commits"
else
  echo "  newer commits (to take in: git diff $JASON_BASE_COMMIT $J):"
  echo "$missing"
fi
