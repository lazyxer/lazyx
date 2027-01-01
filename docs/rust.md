# Rust workspace conventions

The root is a [virtual Cargo workspace](https://doc.rust-lang.org/cargo/reference/workspaces.html).
Keep it free of placeholder packages. Add a member only when it has a
specific responsibility and working code.

## Versioning

The shared version lives in `[workspace.package].version`. Keep `0.1.0`
until the first release. Prepare one version and one root lockfile per
release. An annotated `vX.Y.Z` tag must match every member's version.
An empty workspace has no releasable package.

| Release | Starting at 0.1.0 | Starting at 1.0.0 |
| --- | --- | --- |
| Compatible fix | 0.1.1 | 1.0.1 |
| New feature | 0.2.0 | 1.1.0 |
| Breaking change with migration notes | 0.2.0 | 2.0.0 |

The 0.x increments are our convention during initial development.
Follow [SemVer](https://semver.org/) once the public contract is stable.

## Adding a member

- Create `apps/<name>/` for an application or `crates/<name>/` for a
  reusable library. Register the path in the root `[workspace].members`.
- In the member's `[package]`, set `version.workspace = true` and
  `edition.workspace = true`. Under `[lints]`, set `workspace = true`.
  Review these settings when adding a member. CI compares the resolved
  versions and expects every tracked `Cargo.toml` to belong to this workspace.
- Add shared dependencies to `[workspace.dependencies]` as needed. Keep
  application dependencies out of reusable libraries.
- Run `cargo check --workspace` to update `Cargo.lock` and run the
  [contribution checks](../CONTRIBUTING.md#checks).

## File responsibilities

Keep startup in `main.rs` and a library's public interface in `lib.rs`.
Group related types, operations and unit tests in a feature module.
Split out submodules when a responsibility can change independently.
Put Rust integration tests in the owning member's `tests/` directory.
Root `tests/` contains repository policy tests.
