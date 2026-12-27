Technical maintenance of {{target}} ({{product_desc}}). Dependencies and security only: no change to features, content or design.

1. Run `cargo update` (semver-compatible updates, Cargo.lock only).
2. Run `cargo audit`. For each advisory still reported:
   - if a compatible version fixes it, raise it in Cargo.toml;
   - if the fix needs a major version and the code change stays tiny (a renamed function), make it;
   - otherwise leave it, and explain why in the report.
3. `cargo build --release` and `cargo test` must pass. If an update breaks the build and you cannot fix it simply, roll it back with `cargo update -p <crate> --precise <old version>`.
4. Do not touch the Dockerfile, the CI or the Rust version.

If nothing changed and no advisory is reported, change no file: there will be no pull request.

Otherwise write .agent/REPORT.md, the pull request body: updated crates (before → after), security fixes first (RUSTSEC ids), advisories left and why, and the build and test results.
