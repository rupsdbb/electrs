# Running the GitHub Actions checks

Upload this complete repository to a GitHub branch (including `vendor/bindex` and `.github/workflows/blake2b-ci.yml`). In Actions, select **BLAKE2b build and tests** > **Run workflow**, or push the branch.

The job checks formatting, compiles all targets, builds electrs, tests the Knots header codec and bindex, then runs project tests. The workflow intentionally fails on compiler/test errors. It does not launch Bitcoin Knots, so it does NOT prove end-to-end sync or REST API compatibility.

Note: this is experimental source, not previously compiled. Expect initial failures requiring code fixes. Cargo.lock may be updated by dependency resolution; commit the updated lockfile after a successful run.
