# Rust guidance

Run commands from the repository root.

## Root Rust project

For a new project without a root `Cargo.lock`, run `cargo generate-lockfile` and commit the lockfile.
For a CLI, use `cargo run --locked` to run the default binary.

Run these checks for the root crate.

```bash
cargo fmt --all --check
cargo clippy --locked --all-targets --all-features -- -D warnings
cargo test --locked --all-targets --all-features
cargo build --release --locked
```

See [language configuration](../../docs/language-configuration.md) for the boundary between the shared baseline and project settings.
