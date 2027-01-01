# Maintaining lazyx

Use the [contribution workflow](../CONTRIBUTING.md) for every change. The
maintainer chooses what to merge and when to release. Agents can prepare
changes and check each other's work. A passing job or an agent review
does not grant permission to publish.

## Merge one PR at a time

1. Choose the next ready PR by dependency order. Confirm the proposed
   change still makes sense against the current `main`. Review the final
   diff, test evidence, unresolved risks and any recovery steps. Inspect
   workflow, hook and permission changes directly.
2. Require an up-to-date branch, green `policy` and `rust` checks and resolved
   conversations. Repeat the review for new changes. A green run on an old
   base can miss an interaction with the preceding PR. Refresh only the next
   PR in line to avoid unnecessary CI runs.
3. Squash with the reviewed title. Check the resulting commit on `main`.
   If it fails, [restore main](../CONTRIBUTING.md#recover-from-a-regression)
   before continuing.

## Verify GitHub settings

These are target settings. Editing a workflow file cannot require a check
on GitHub. Verify the destination with `gh repo view` and inspect the active
[rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets).

```sh
gh api 'repos/{owner}/{repo}/rules/branches/main'
gh api 'repos/{owner}/{repo}/rulesets?targets=tag'
```

- On `main`, require a PR, resolved threads and linear history. Block force
  pushes and deletion. Keep the bypass list empty. Set required approvals
  to zero while the maintainer is the only reviewer. Revisit that count
  when another person can consistently review changes.
- Require `policy` and `rust` from GitHub Actions. Enable **Require branches
  to be up to date before merging**. Check both job names on a real PR
  before requiring or renaming them. Until enforced, verify manually.
- Enable only **Squash and merge**, default to the PR title and delete
  merged topic branches. Keep automatic merging off.
- Before the first release, protect `v*` tags against updates and deletion.
  If other writers join, restrict creation to release maintainers in a
  separate ruleset so they cannot bypass the immutability rules.

## Release a stable version

An empty workspace cannot be released. Once there is a package, release
on demand from a verified commit on `main`. Reserve tags beginning
with `v` for annotated `vX.Y.Z` releases, such as `v0.1.0`. Use
[SemVer](https://semver.org/) and document breaking changes and migrations
even during initial development. Maintain one release line until supporting
an older version independently becomes necessary.

1. Select the distribution channel and confirm distribution rights. For
   crates.io, confirm the package name is available for the first release,
   set the description and license or license file, and review the
   [Cargo publishing guide](https://doc.rust-lang.org/cargo/reference/publishing.html).
   Set `[workspace.package].version` in the root `Cargo.toml`. Run
   `cargo check --workspace` to refresh the root `Cargo.lock` and review
   the diff. All members must inherit that version. Record the changes,
   compatibility notes and verification in a normal PR.
2. After squash, fetch `origin` and record the exact commit whose two
   `main` checks passed. Verify it includes the release tag workflow. In a
   clean checkout of that SHA, [install the pinned toolchain](../CONTRIBUTING.md#set-up-your-clone)
   and run the project checks. For binaries, run
   `cargo build --release --locked -p <package>` and smoke-test the
   executable on each intended target. For a crate, inspect
   `cargo package --list --locked -p <package>` and run
   `cargo publish --dry-run --locked -p <package>` before tagging.
3. With the maintainer's approval, create the annotated tag at the recorded
   SHA. Review `git show <tag>` and the outgoing history. Push just that tag
   to the named upstream remote. For example, for version 0.1.0 use
   `git tag -a v0.1.0 <verified-sha> -m "Release v0.1.0"` and
   `git push origin refs/tags/v0.1.0`.
4. Wait for the read-only `release-tag` job. It checks the annotation,
   reachability from `main` and the tagged root and member versions.
   CI uses the toolchain pinned on `main` to inspect the tagged manifests
   as data, including members outside the default build. The local hook
   checks against the remote-tracking branch before the push. CI runs
   after the push. Neither step publishes a binary or crate.
5. With explicit release approval, attach the tested binaries and checksums
   to a GitHub release for that tag or publish the inspected crate from the
   same clean commit. Verify the published version and artifacts. If a
   release is broken, warn users and ship a corrected version from a fix
   PR. Never reuse or move a published version.
