# Bitcoin Knots BLAKE2b support

From height **961640** on mainnet (150308 on testnet4) Bitcoin Knots blocks carry a
164-byte "header v2" whose block hash is BLAKE2b-based; earlier blocks keep the 80-byte
header and double SHA256. `src/knots.rs` reads, writes and hashes both, and electrs stores
and serves each header in its own size.

## Index compatibility

electrs keeps its index in RocksDB (`db_dir`). Whether an existing index can be kept:

| From | To | Index |
|---|---|---|
| this repository, any `v0.11.1-blake2b.N` | a later `v0.11.1-blake2b.M` | **kept**, unless the release's RELEASE-NOTES.md entry says otherwise |
| jasonsopko `v0.10.10-blake2b.N` (RocksDB 7.8) | `v0.11.1-blake2b.N` (RocksDB 9.10) | **expected to be kept**, not yet tested: RocksDB 9.10 reads files 7.8 wrote, electrs's index format (`CURRENT_FORMAT` 0) is unchanged, and romanz's 0.11.0 notes rule out only the opposite direction |
| `v0.11.1-blake2b.N` | jasonsopko `v0.10.10-blake2b.N` or any electrs 0.10 | **fresh index**: RocksDB 7.8 cannot read what 9.10 wrote |
| electrs without BLAKE2b support, stopped at the fork | this repository | probably kept (the rows below the fork are the same), **untested**: start a fresh index to be sure |
| this repository | romanz 0.12 or later | **fresh index** (bindex), and not possible with Knots yet: see UPSTREAM.md |

A fresh index: stop electrs, delete `db_dir`, start it. Mainnet takes hours on small
machines. Every release states "index kept" or "fresh index required" in its
[RELEASE-NOTES.md](../RELEASE-NOTES.md) entry and its tag message.

## Tests

| Test | Checks | Needs |
|---|---|---|
| `cargo test --locked` | BLAKE2b-256 vectors; legacy headers unchanged; Knots's own header v2 vectors (`src/knots_vectors.json`, from Knots's `src/test/data/block_header_v2.json`); truncated, overlong and malformed headers and blocks | nothing |
| `KNOTS_NODE_VECTORS=FILE cargo test knots_node_vectors` | electrs's decoding, serialization and block hash of every header in FILE equal what a Knots node reports | a vector file (below) |
| `tests/knots-regtest.py ELECTRS BITCOIND [BITCOIN_CLI] [--vectors FILE]` | electrs against a Knots regtest node across the fork: every header from genesis compared with Knots, `block.headers` across the fork, the `headers.subscribe` notification of the first v2 block, history / balance / merkle proof / `transaction.get` / `id_from_pos` for a payment in a v2 block, restarts just before and after the fork, a reorg of v2 blocks and a reorg across the fork itself | a Knots `bitcoind` with `-testactivationheight=blake2b@` (29.4.1 or later), Python 3 |
| `contrib/knots-check.py HOST PORT` | a running mainnet electrs: header sizes at 961639/961640, `block.headers` across the fork, a payment from a BLAKE2b block | a synced mainnet server |

Vector files come from Knots itself, not from another electrs:
`tests/knots-regtest.py --vectors FILE` writes the regtest chain's headers with Knots's
`getblockhash`; `contrib/knots-vectors.py --cookie COOKIE FROM TO > FILE` reads any range from
a running node (read-only RPC), e.g. mainnet `961600 961700` across the fork.

CI (`.github/workflows/rust.yml`) runs the cargo tests, formatting and clippy on every push
to `main` or a `blake2b-*` branch, and the `knots` job runs `tests/knots-regtest.py` against Bitcoin
Knots 29.5.1 (release binary, pinned by SHA-256 from its signed `SHA256SUMS`) and checks the
resulting vectors with `knots_node_vectors`.

## Releases and verification

Release tags are `v<romanz release>-blake2b.<N>`, annotated and signed with

```
2426 BD3C 0493 2731 B54C  C077 EAE0 3471 D68D E8F2   rupsdbb, ed25519
```

published at https://github.com/rupsdbb.gpg. To check one:

```sh
git clone https://github.com/rupsdbb/electrs.git && cd electrs
contrib/verify-release.sh v0.11.1-blake2b.3
```

It uses a temporary keyring (yours is not touched), refuses anything but a good signature
by that key, and lists the romanz base and every commit since it. By hand:
`curl -fsSL https://github.com/rupsdbb.gpg | gpg --import`, then
`git verify-tag v0.11.1-blake2b.3` and compare the fingerprint above.

A release tag's message says what changed and whether the index is kept.
