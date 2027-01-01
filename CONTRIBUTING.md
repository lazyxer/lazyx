# Contributing to lazyx

## Set up your clone

Use [rustup](https://rustup.rs/) and Python 3.9 or newer. Run these
commands from the repository root to install the pinned Rust toolchain
with rustfmt and Clippy and enable Git hooks for this clone.

```sh
rustup toolchain install --no-self-update
python3 scripts/install_hooks.py
```

Rerun the rustup command when [rust-toolchain.toml](rust-toolchain.toml)
changes. Check `rustup show active-toolchain` if your version differs from
CI. A local directory override or `RUSTUP_TOOLCHAIN` can take precedence.
See the [Rust project conventions](docs/rust.md) for upgrades and layout.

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

## Plan one reviewable change

We use [GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow).
`main` is the only long-lived branch. Every change, including a maintainer's
fix, goes through a pull request (PR) to `main`. Keep it small enough to
review and revert on its own. Split multi-day work into working increments.
For a breaking change or a cross-cutting refactor, agree on the design and
migration before coding. Small fixes can go straight to a PR. Follow
[SECURITY.md](SECURITY.md) for suspected vulnerabilities.

Start a fresh branch from the current upstream `main`. Use a
[commit type](#commit-subjects-and-pr-titles) followed by `/` and lowercase
letters or digits in words separated by single hyphens. These examples
assume `origin` points to this project. Check the remote first, especially
in a fork or a clone with multiple remotes.

```sh
git fetch origin
git worktree add --no-track -b fix/parse-input ../lazyx-parse-input origin/main
cd ../lazyx-parse-input
```

Give each concurrent task one owner, branch and worktree. Agree on the files
and interfaces each person or agent will change. Serialize edits to shared
files such as `Cargo.lock`. Worktrees have separate indexes but share refs
and hooks. Coordinate hook updates across tasks.

If B needs A, land the smallest useful part of A first. Start B from the
updated `main`. A squash creates a new commit, so basing B on A's topic
branch can bring A's changes back into B's PR diff. If B is already in
progress, bring the updated `main` into B and review the three-dot diff.

## Submit a change

1. Keep each commit focused. Add tests for behavior changes and update any
   affected documentation. Keep `Cargo.lock` in version control.
2. Run the [checks](#checks). Review `git log -p origin/main..HEAD` and
   `git diff origin/main...HEAD` before pushing the topic branch. Review
   binary changes and conflict resolutions separately.
3. Open a PR to `main` explaining why the change is needed and how it was
   tested. Use a draft for early feedback or an unresolved dependency.
4. [Sync with the latest main](#sync-before-merging), resolve review threads
   and wait for `policy` and `rust` to pass on the current PR. The maintainer
   reviews the final diff and uses **Squash and merge** with the PR title
   as the subject. A second person's approval is optional while there is
   only one maintainer.
5. Verify both checks on the resulting `main` commit. Retire the topic
   branch after merge. Check the worktree for uncommitted and ignored files
   before removing it. Start follow-up work from a fresh `main`.

### Sync before merging

When several PRs are ready, choose the merge order and update the next PR
in line. Even changes in separate files can break a shared interface. If
`main` advances again, repeat the check. On a clean topic branch, run
`git fetch origin` and `git merge-base --is-ancestor origin/main HEAD`.
Exit status 0 means the branch includes that version of `main`.

For unpublished work you can rebase onto `origin/main`. Preserve published
history, including on topic branches. If a published branch is behind,
merge `origin/main` **into the topic branch** with
`git merge --no-commit origin/main`. Resolve conflicts, stage the resolutions
and review `git diff --cached`. If a merge is pending, commit it with a
subject such as `chore: sync main before review`. Rerun checks and review
the outgoing changes before pushing. Never force-push a shared branch.
Only the final squash commit lands on `main`.

### Recover from a regression

If `main` fails, pause unrelated merges and releases. Fix a small, understood
failure promptly or revert the squash commit in a new PR. From a clean
`revert/<short-description>` branch based on the latest `main`, run
`git revert --no-commit <squash-sha>`, inspect `git diff --cached` and
commit with a subject such as `revert: restore the previous input format`.
Record the affected PR and any data recovery steps. Run the same checks
and verify the recovery on `main`. Preserve published history.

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

The commit hook checks the subject format and length. CI checks the PR
title and the resulting subjects on `main`, excluding GitHub's trailing
` (#123)` on the latter. Reviewers check language and meaning. The push
hook checks destination branch names and blocks non-fast-forward updates
on every remote. CI checks branch names only for same-repository PRs.
It checks titles and incoming history for both same-repository and fork PRs.

See the [maintainer guide](docs/maintaining.md) for repository rules,
merge decisions and releases.

## Checks

Run these from the repository root.

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
cargo metadata --locked --no-deps --format-version 1
```

If `workspace_members` is empty, verify the empty lockfile with
`cargo generate-lockfile --offline` and `git diff --exit-code -- Cargo.lock`.
There are no Rust targets to build or test. Once the workspace has a
member, run the following checks as well.

```sh
cargo fmt --all -- --check
cargo clippy --config "build.warnings='deny'" --locked --workspace --all-targets
cargo test --locked --workspace
cargo build --locked --workspace --release
```

### Platform checks

CI skips the platform matrix only for a verified empty workspace.
With members, the required `rust` check collects the Linux, macOS and
Windows results. CI checks formatting once on Linux. To reproduce the
Android check on Linux, run

```sh
rustup target add aarch64-linux-android
cargo clippy --config "build.warnings='deny'" --locked --workspace --all-targets \
  --target aarch64-linux-android
```

For iOS use macOS with Xcode and the device and simulator SDKs.

```sh
rustup target add aarch64-apple-ios aarch64-apple-ios-sim
cargo clippy --config "build.warnings='deny'" --locked --workspace --all-targets \
  --target aarch64-apple-ios --target aarch64-apple-ios-sim
```

When adding a platform-specific member, scope the relevant checks to its
supported targets in the same change. Mobile checks skip final linking
and execution. Verify native builds and runtime behavior on the relevant
platforms before claiming support.
Release builds use [path trimming](https://doc.rust-lang.org/cargo/reference/profiles.html#trim-paths).
Inspect distribution files for local paths and keep path maps and debug
symbols private.
