# lazyx

lazyx is a virtual Cargo workspace with no crates yet. Add a package when
there is a feature to implement. There is no executable or release yet.

## Inspect the workspace

Use [rustup](https://rustup.rs/) to install the stable release pinned in
[rust-toolchain.toml](rust-toolchain.toml). The project uses Rust 2024.

```sh
rustup toolchain install --no-self-update
cargo metadata --locked --no-deps --format-version 1
```

## Contributing

See [Rust project conventions](docs/rust.md) for versioning and source
layout. See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, checks and the
pull request workflow. Report vulnerabilities privately using
[SECURITY.md](SECURITY.md).

## License

This repository is public. No open-source license has been granted yet.
