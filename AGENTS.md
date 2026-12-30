# Working in lazyx

Follow [CONTRIBUTING.md](CONTRIBUTING.md) for setup, commit subjects, PR titles,
and checks.

- Inspect the working tree first. Preserve unrelated changes and keep the diff
  focused on the requested task.
- Treat `docs/research/` as private local material. Keep its contents, local
  paths, and private context out of patches, commit messages, PRs, and logs.
  Never clean or move local research as part of routine development.
- Stage only intended paths or hunks. Review `git diff --cached` before each
  commit and every outgoing commit before pushing. Keep hooks enabled.
- Add tests for changed behavior. Run the checks in the contribution guide.
  Report any skipped or failed checks and the reason.
- Use short-lived branches and pull requests targeting `main`. Use squash
  merges only. Keep commits, pushes and merges within the requested scope.
  Preserve published history.
