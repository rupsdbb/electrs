#!/bin/bash
# Verify a release tag of rupsdbb/electrs and show what it contains.
#
#   contrib/verify-release.sh TAG          e.g. contrib/verify-release.sh v0.11.1-blake2b.3
#
# Run it in a clone of https://github.com/rupsdbb/electrs. It:
#   1. fetches the tag, and the release key from https://github.com/rupsdbb.gpg into a
#      temporary keyring (your own keyring is not used or changed);
#   2. checks that the key is the one below, and that the tag is an annotated tag with a
#      good signature by it;
#   3. prints the commit, the upstream commits it is based on (contrib/upstream.env in the
#      tagged commit), and every commit of this repository up to it, with its signature
#      status (G: good).
# Exit status 0 only when the tag verifies.
set -euo pipefail
KEY=2426BD3C04932731B54CC077EAE03471D68DE8F2
TAG=${1:?usage: $0 TAG}
[[ $TAG =~ ^v[0-9A-Za-z.+-]+$ ]] || { echo "bad tag name $TAG" >&2; exit 2; }
cd "$(git rev-parse --show-toplevel)"

G=$(mktemp -d); trap 'rm -rf "$G"' EXIT
export GNUPGHOME=$G
git fetch -q https://github.com/rupsdbb/electrs.git "+refs/tags/$TAG:refs/tags/$TAG"
curl -fsSL https://github.com/rupsdbb.gpg | gpg --batch --quiet --import 2>/dev/null
gpg --batch --with-colons --list-keys "$KEY" >/dev/null 2>&1 || { echo "https://github.com/rupsdbb.gpg does not contain $KEY" >&2; exit 1; }
echo "$KEY:6:" | gpg --batch --quiet --import-ownertrust

[ "$(git cat-file -t "refs/tags/$TAG")" = tag ] || { echo "$TAG is not an annotated tag" >&2; exit 1; }
out=$(git verify-tag --raw "refs/tags/$TAG" 2>&1) || { echo "$out" >&2; echo "BAD: $TAG has no valid signature" >&2; exit 1; }
grep -q "VALIDSIG $KEY " <<<"$out" || { echo "BAD: $TAG is not signed by $KEY" >&2; exit 1; }
commit=$(git rev-parse "refs/tags/$TAG^{commit}")
echo "GOOD: $TAG is signed by $KEY"
echo "commit $commit"
git tag -l --format='%(contents:subject)' "$TAG" | sed 's/^/message: /'

echo "based on (contrib/upstream.env at $TAG):"
git show "$commit:contrib/upstream.env" | grep -E '^(ROMANZ_BASE|ROMANZ_BASE_COMMIT|JASON_BRANCH|JASON_BASE_COMMIT)=' | sed 's/^/  /'
echo "commits up to $TAG (signature, author, subject):"
git log --reverse --format='  %h %G? %<(12,trunc)%an %s' "$commit"
