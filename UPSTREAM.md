# Upstream

This repository's source comes from two upstreams. It does not carry their git history:
`contrib/upstream.env` names the exact upstream commits, `contrib/upstream-status.sh` lists
what either upstream has that is not taken in yet, and this file records what was taken.

| Upstream | What | Taken |
|---|---|---|
| [romanz/electrs](https://github.com/romanz/electrs) | electrs itself, by Roman Zeyde and the electrs contributors | release **v0.11.1**, commit [`35216c6`](https://github.com/romanz/electrs/commit/35216c6d30148be8e6763d913d437330f431fc03): the whole source |
| [jasonsopko/electrs](https://github.com/jasonsopko/electrs), branch `blake2b` | Bitcoin Knots BLAKE2b (header v2) support, by Jason Sopko, written on v0.10.10 | all 7 commits up to tag `v0.10.10-blake2b.4`, commit [`e04e874`](https://github.com/jasonsopko/electrs/commit/e04e87459b19333dc25e4610588ba40ca5babf1a), carried onto v0.11.1 (only `Cargo.lock` and one import line adapted) |

Credits for each release (whose work was taken, which commits, what was added here) are in
[RELEASE-NOTES.md](RELEASE-NOTES.md).

## Releases

| Tag | romanz base | jasonsopko up to | Index |
|---|---|---|---|
| `v0.11.1-blake2b.3` | v0.11.1 | `e04e874` (`v0.10.10-blake2b.4`) | an index from `.1` or `.2` is kept; others: [RELEASE-NOTES.md](RELEASE-NOTES.md) |

Release numbers continue from `v0.11.1-blake2b.2`, the last release made in this
repository's earlier form (which carried romanz's history); the code of `.3` is the code
of `.2` plus tests, CI, tooling, documentation and a clippy fix in `src/mempool.rs`.

## Taking in upstream changes

Without shared history, upstream changes come in as diffs between the recorded upstream
commit and the new one:

- **A new romanz v0.11.x release:**
  `git diff $ROMANZ_BASE_COMMIT refs/upstream/romanz/tags/v0.11.N | git apply -3` (after
  `contrib/upstream-status.sh` has fetched it), resolve conflicts, update `ROMANZ_BASE` and
  `ROMANZ_BASE_COMMIT` in `contrib/upstream.env` and the table above, run the tests, and
  tag `v0.11.N-blake2b.1` with a RELEASE-NOTES.md entry. The romanz release notes say
  whether it changes the index; carry that into the entry and the tag message.
- **New jasonsopko/blake2b commits:** the same with
  `git diff $JASON_BASE_COMMIT refs/upstream/jasonsopko/blake2b`, then update
  `JASON_BASE_COMMIT`, credit his commits in RELEASE-NOTES.md, and tag the next `-blake2b.N`.
- **romanz v0.12 and later** replace the index with bindex and need Bitcoin Core 31+; the
  BLAKE2b support would have to be written again for bindex. Not taken in.

Before tagging: `cargo test --locked`, `cargo fmt --all -- --check`,
`cargo clippy -- -D warnings`, and `tests/knots-regtest.py` against a Knots node binary (see
[doc/knots-blake2b.md](doc/knots-blake2b.md#tests)). CI runs all of them on every push.
