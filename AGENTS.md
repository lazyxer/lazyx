# Working in lazyx

Follow [CONTRIBUTING.md](CONTRIBUTING.md) for setup, commit subjects, PR titles,
and checks.

- Inspect the working tree first. Preserve unrelated changes and keep the diff
  focused on the requested task.
- Give each independent task its own worktree and short-lived branch. Before
  agents work in parallel, agree on who edits shared files, which tasks depend
  on others, and the merge order. Leave unresolved decisions to the maintainer.
- Treat `docs/research/` as private local material. Keep its contents, local
  paths, and private context out of patches, commit messages, PRs, and logs.
  Never clean or move local research as part of routine development.
- Stage only intended paths or hunks. Review `git diff --cached` before each
  commit and every outgoing commit before pushing. Keep hooks enabled.
- Add tests for changed behavior. Run the checks in the contribution guide.
  Report any skipped or failed checks and the reason.
- Target `main` through pull requests. Sync the topic branch before merging
  and use squash merges only on `main`. Preserve published history and commit
  only within the requested scope.
- The maintainer decides what to merge and release. Push, open or merge a
  PR, tag, or publish only when the maintainer explicitly authorizes that
  action for the task.
