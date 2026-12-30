# Contributing to lazyx

## Set up your clone

Use stable Rust with `rustfmt` and `clippy`, plus Python 3.9 or newer. Run
the following commands from the repository root to install the Rust components
and enable Git hooks for this clone.

```sh
rustup component add rustfmt clippy
python3 scripts/install_hooks.py
```

Review the scripts before installing. The installer copies them into the
clone's Git hooks directory. Run it again after reviewing a policy update.
It leaves custom hook locations and existing third-party hooks alone.

## Keep private work local

Keep research notes, source captures, and drafts in `docs/research/`. This
directory is ignored by Git. Back up local notes separately. Cleanup commands
such as `git clean -fdX` can delete ignored files. Write public documentation
separately and check it for private details and links to local files.

Keep credentials, local configuration, and build output out of commits.
Stage specific paths or hunks. Review `git diff --cached` before committing
and inspect every outgoing commit before pushing. A public branch can expose
files even if a later commit removes them.

The hooks check the index, commit subjects and outgoing history. The built-in
content check covers a few common token patterns and private key headers.
Review the actual content too, including examples and screenshots.

## Submit a change

1. Start a short-lived `<type>/<short-description>` branch from the latest
   `main`, such as `fix/parse-input`. Use separate worktrees for parallel tasks.
2. Keep each commit focused. Add tests for behavior changes and update any
   affected documentation. Keep `Cargo.lock` in version control.
3. Run the checks below. Open a pull request against `main` with the reason
   for the change and the verification results.
4. Keep the branch current with `main`, wait for `policy` and `rust` to pass,
   and resolve review comments. The maintainer uses **Squash and merge** with
   the PR title as the commit subject. While the project has one maintainer,
   reviewer approval is optional.

All changes to `main` go through a pull request, including the maintainer's.
To undo a merged change, open a new PR that reverts the squash commit.

## Commit subjects and PR titles

Use English [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/)
with a subject of at most 72 characters. Use an imperative summary and an
optional lowercase scope. For breaking changes, add `!` before the colon
and explain the migration in the PR.

```text
fix(parser): reject empty input
docs: explain the local setup
```

Allowed types are `feat`, `fix`, `refactor`, `perf`, `docs`, `test`, `build`,
`ci`, `chore`, and `revert`.

## Checks

Run these from the repository root.

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
cargo fmt --all -- --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked --workspace
```
