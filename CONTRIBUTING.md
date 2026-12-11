# Contributing

Contributions that improve safety, correctness, documentation, or usability are welcome. For substantial changes, open an issue first to discuss the design and scope.

## Development setup

Requirements: Python 3.12 or newer, `uv`, Node.js 22 or newer, pnpm 12, and the Rust stable toolchain with Cargo.

```bash
git clone https://github.com/ranajahanzaib/computer-use-step-verifier.git
cd computer-use-step-verifier
uv sync --locked
pnpm install --frozen-lockfile
```

## Before opening a pull request

Run the checks relevant to the change:

```bash
make lint
make typecheck
make test
cargo fmt --all -- --check
cargo test --workspace
cargo clippy --workspace --all-targets -- -D warnings
```

Include focused tests for behavior changes. Document security implications and update the README or architecture documentation when public behavior changes. Keep benchmark measurements reproducible and distinguish synthetic fixtures from live OSWorld results.

Pull requests should describe the user-visible change, its motivation, and the checks performed. Do not include credentials, personal data, or unlicensed benchmark assets.
