# Header support implementation, unverified development build

Implemented in vendored bindex: mixed 80/164-byte REST header stream decoding; Knots header hash verification; variable-length RocksDB header row serialization; variable block-header offsets for tx positions; bitcoin_slices legacy view for transaction indexing; Electrum header serialization through Knots header codec. Existing 80-byte DB header rows remain readable.

WARNING: compiled (Debian 13, Rust 1.85.1, Debian's librocksdb 9.10) and unit-tested only: electrs 9/9 tests pass, bindex 11/13 (test_client_bitcoind and test_chain_bitcoind fail with HTTP 404: they need a node with Bitcoin Core 31 REST). No integration test against a Bitcoin Knots node. Knots REST /rest/spenttxouts and /rest/blockpart availability not established. Do not deploy against live funds or overwrite an index. Verify all Knots vectors, reorgs, historical sync and Electrum wallet compatibility before use.
