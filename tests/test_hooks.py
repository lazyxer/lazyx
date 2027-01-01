"""Exercise the installed Git hooks against a local bare remote."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class HookTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        self.repo = home / "work tree"
        self.repo.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        # Keep the installed Cargo toolchain available under an isolated HOME.
        self.env.setdefault("RUSTUP_HOME", str(Path.home() / ".rustup"))
        self.env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

        scripts = self.repo / "scripts"
        scripts.mkdir()
        for script in (ROOT / "scripts").glob("*.py"):
            shutil.copy2(script, scripts)
        shutil.copy2(ROOT / ".gitignore", self.repo)
        shutil.copy2(ROOT / "rust-toolchain.toml", self.repo)

        self.git("init", "-b", "main")
        self.git("config", "user.name", "Hook Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("init", "--bare", "-b", "main", str(home / "remote.git"))
        self.git("remote", "add", "origin", str(home / "remote.git"))
        (self.repo / "Cargo.toml").write_text(
            '[package]\nname = "example"\nversion = "0.1.0"\nedition = "2024"\n'
        )
        self.git("add", "scripts", ".gitignore", "Cargo.toml", "rust-toolchain.toml")
        self.git("commit", "-m", "chore: initialize project")
        self.git("push", "origin", "main")
        self.git("switch", "-c", "feat/help")
        self.command(sys.executable, "scripts/install_hooks.py")

    def command(self, *args, reject=False):
        result = subprocess.run(
            args, cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=30
        )
        log = f"{args!r}\n{result.stdout}{result.stderr}"
        if reject:
            self.assertNotEqual(result.returncode, 0, log)
        else:
            self.assertEqual(result.returncode, 0, log)
        return result

    def git(self, *args, reject=False):
        return self.command("git", *args, reject=reject)

    def ci(self, payload, reject=False):
        event = self.repo / "event.json"
        event.write_text(json.dumps(payload))
        self.env["GITHUB_EVENT_PATH"] = str(event)
        return self.command(sys.executable, "scripts/policy.py", "ci", reject=reject)

    def stage(self, path):
        file = self.repo / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.touch()
        self.git("add", "-f", "--", path)

    def test_allows_template_and_feature_push(self):
        self.stage(".env.example")
        self.git("commit", "-m", "feat(cli): add a help flag")
        self.git("push", "origin", "feat/help")

    def test_rejects_invalid_message(self):
        self.stage("README.md")
        for title in ("update stuff", "fix: " + "a" * 68, "feat(scope): "):
            self.git("commit", "-m", title, reject=True)

    def test_checks_staged_contents_without_printing_credentials(self):
        example = "-----BEGIN " + "PRIVATE KEY-----"
        sample = self.repo / "sample.txt"
        sample.write_text(example)
        self.git("add", "sample.txt")
        sample.write_text("safe")
        result = self.git("commit", "-m", "test: add sample", reject=True)
        self.assertIn("Possible credential", result.stderr)
        self.assertNotIn(example, result.stderr)
        self.git("add", "sample.txt")
        self.git("commit", "-m", "test: add sample", "-m", example, reject=True)
        self.git("commit", "-m", "test: add sample")

    def test_reinstall_preserves_foreign_hook(self):
        self.command(sys.executable, "scripts/install_hooks.py")
        hook = self.repo / ".git/hooks/pre-push"
        hook.write_text("# custom hook\n")
        self.command(sys.executable, "scripts/install_hooks.py", reject=True)
        self.assertEqual(hook.read_text(), "# custom hook\n")

    def test_ci_validates_pr_title_branch_and_history(self):
        base = self.git("rev-parse", "main").stdout.strip()

        def check(title="docs: explain the policy", ref="docs/check-policy", repo_id=1, reject=False):
            head = self.git("rev-parse", "HEAD").stdout.strip()
            self.ci({"pull_request": {
                "head": {"sha": head, "ref": ref, "repo": {"id": repo_id}},
                "base": {"sha": base, "ref": "main", "repo": {"id": 1}},
                "title": title,
            }}, reject=reject)

        self.stage("docs/research.md")
        self.git("commit", "-m", "docs: explain the policy")
        check()
        check("invalid title", reject=True)
        check(ref="patch-1", reject=True)
        check(ref="patch-1", repo_id=2)
        check("invalid title", ref="patch-1", repo_id=2, reject=True)
        self.stage("research/private.txt")
        self.git("commit", "--no-verify", "-m", "docs: add notes")
        self.git("rm", "--", "research/private.txt")
        self.git("commit", "-m", "docs: remove notes")
        check(reject=True)

    def test_ci_checks_each_main_subject_excluding_the_pr_number(self):
        event = {"ref": "refs/heads/main", "before": self.git("rev-parse", "main").stdout.strip()}
        title = "fix: " + "a" * 67
        self.git("commit", "--allow-empty", "--no-verify", "-m", title + " (#123)")
        event["after"] = self.git("rev-parse", "HEAD").stdout.strip()
        self.ci(event)
        self.git("commit", "--allow-empty", "--no-verify", "-m", title + "b (#124)")
        self.git("commit", "--allow-empty", "-m", "docs: explain usage (#125)")
        event["after"] = self.git("rev-parse", "HEAD").stdout.strip()
        self.ci(event, reject=True)

    def test_rejects_force_added_private_files(self):
        for path in ("docs/research/note.md", "docs/ReSeArCh/test.html", ".env", "app/.ENV"):
            with self.subTest(path=path):
                self.stage(path)
                self.git("commit", "-m", "docs: add notes", reject=True)
                self.git("reset", "HEAD", "--", path)

    def test_rejects_push_to_main_from_feature_branch(self):
        self.stage("README.md")
        self.git("commit", "-m", "docs: explain usage")
        self.git("push", "origin", "HEAD:refs/heads/main", reject=True)
        result = self.git("push", "origin", "--delete", "main", reject=True)
        self.assertIn("pull request", result.stderr)

    def test_checks_remote_branch_name(self):
        for branch in ("topic/help", "fix/Help", "fix/help--text", "fix/help/text"):
            with self.subTest(branch=branch):
                self.git("push", "origin", f"HEAD:refs/heads/{branch}", reject=True)
        self.git("push", "origin", "HEAD:refs/heads/fix/help-v2")

    def test_push_preserves_unicode_whitespace_in_local_ref(self):
        local = "legacy\u00a0branch"
        self.git("branch", local)
        self.git("push", "origin", f"refs/heads/{local}:refs/heads/feat/legacy-branch")

    def test_allows_fast_forward_and_cleanup_but_rejects_rewrite(self):
        self.git("push", "origin", "feat/help")
        self.git("commit", "--allow-empty", "-m", "feat: add help")
        self.git("push", "origin", "feat/help")
        self.git("push", "origin", "+HEAD~1:refs/heads/feat/help", reject=True)
        self.git("push", "origin", "--delete", "feat/help")

    def test_checks_tag_message_even_on_clean_history(self):
        self.git("tag", "-a", "clean", "-m", "Release candidate")
        self.git("push", "origin", "refs/tags/clean")
        self.git("tag", "-a", "unsafe", "-m", "-----BEGIN " + "PRIVATE KEY-----")
        result = self.git("push", "origin", "refs/tags/unsafe", reject=True)
        self.assertIn("Possible credential in tag annotation", result.stderr)

    def test_checkout_pins_a_stable_rust_release(self):
        active = self.command("rustup", "show", "active-toolchain").stdout.split()[0]
        release = self.command("rustc", "--version").stdout.split()[1]
        self.assertRegex(release, r"^[0-9]+\.[0-9]+\.[0-9]+$")
        self.assertTrue(active.startswith(release + "-"), active)

    def test_release_checks_use_the_checkout_toolchain(self):
        # Cargo must not follow a toolchain override above the temporary manifests.
        scratch = self.repo.parent / "scratch"
        scratch.mkdir()
        (scratch / "rust-toolchain.toml").write_text("[toolchain]\nchannel = []\n")
        self.env["TMPDIR"] = str(scratch)
        self.env.pop("RUSTUP_TOOLCHAIN", None)
        ref = "refs/tags/v0.1.0"
        self.git("tag", "-a", "v0.1.0", "-m", "Release")
        self.git("push", "origin", ref)
        oid = self.git("rev-parse", ref).stdout.strip()
        self.ci({"ref": ref, "before": "0" * len(oid), "after": oid, "deleted": False})

    def test_empty_workspace_passes_ci_but_cannot_be_released(self):
        base = self.git("rev-parse", "HEAD").stdout.strip()
        (self.repo / "Cargo.toml").write_text(
            '[workspace]\nmembers = []\nresolver = "3"\n'
            '[workspace.package]\nversion = "0.1.0"\nedition = "2024"\n'
        )
        self.git("commit", "-am", "build: start with an empty workspace")
        head = self.git("rev-parse", "HEAD").stdout.strip()
        self.ci({"pull_request": {
            "head": {"sha": head, "ref": "build/workspace", "repo": {"id": 1}},
            "base": {"sha": base, "repo": {"id": 1}},
            "title": "build: start with an empty workspace",
        }})
        self.ci({"ref": "refs/heads/main", "before": base, "after": head})
        self.git("update-ref", "refs/remotes/origin/main", head)
        self.git("tag", "-a", "v0.1.0", "-m", "Release")
        ref = "refs/tags/v0.1.0"
        event = {"ref": ref, "before": "0" * len(head), "after": head, "deleted": False}
        for result in (self.git("push", "origin", ref, reject=True),
                       self.ci(event, reject=True)):
            self.assertIn("Cannot release an empty workspace", result.stderr)

    def test_missing_member_is_not_an_empty_workspace(self):
        (self.repo / "Cargo.toml").write_text(
            '[workspace]\nmembers = ["missing"]\nresolver = "3"\n'
        )
        self.git("commit", "-am", "test: reference a missing member")
        result = self.ci({"ref": "refs/heads/main", "before": "HEAD~1",
                          "after": "HEAD"}, reject=True)
        self.assertIn("Cannot resolve Cargo.toml", result.stderr)

    def commit_workspace(self, *, app=None, core=None):
        (self.repo / "Cargo.toml").write_text(
            '[workspace]\nmembers = ["apps/demo", "crates/model"]\n'
            'default-members = ["apps/demo"]\nresolver = "3"\n'
            '[workspace.package]\nversion = "0.1.0"\nedition = "2024"\n'
            '[workspace.dependencies]\nmodel = { path = "crates/model" }\n'
        )
        for directory, version in (("apps/demo", app), ("crates/model", core)):
            member = self.repo / directory
            member.mkdir(parents=True)
            field = 'version.workspace = true' if version is None else f'version = "{version}"'
            manifest = f'[package]\nname = "{member.name}"\n{field}\nedition.workspace = true\n'
            if directory == "apps/demo":
                manifest += '[dependencies]\nmodel.workspace = true\n'
            (member / "Cargo.toml").write_text(manifest)
        self.git("add", "Cargo.toml", "apps", "crates")
        self.git("commit", "-m", "build: create workspace")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")

    def test_workspace_release_reads_only_the_tagged_manifests(self):
        self.commit_workspace()
        self.git("tag", "-a", "v0.1.0", "-m", "Release")
        oid = self.git("rev-parse", "v0.1.0").stdout.strip()
        (self.repo / "Cargo.toml").write_text("uncommitted edits")
        (self.repo / "crates/model/Cargo.toml").write_text("uncommitted edits")
        self.git("push", "origin", "refs/tags/v0.1.0")
        self.ci({"ref": "refs/tags/v0.1.0", "before": "0" * len(oid),
                 "after": oid, "deleted": False})

    def test_rejects_version_drift_in_non_default_member(self):
        self.commit_workspace(core="0.2.0")
        self.git("tag", "-a", "v0.1.0", "-m", "Release")
        oid = self.git("rev-parse", "v0.1.0").stdout.strip()
        event = {"ref": "refs/tags/v0.1.0", "before": "0" * len(oid),
                 "after": oid, "deleted": False}
        for result in (self.git("push", "origin", event["ref"], reject=True),
                       self.ci(event, reject=True)):
            self.assertIn("workspace Cargo.toml version", result.stderr)

    def test_pr_checks_globbed_members_in_merge_snapshot(self):
        self.commit_workspace()
        base = self.git("rev-parse", "HEAD").stdout.strip()
        manifest = self.repo / "Cargo.toml"
        manifest.write_text(manifest.read_text().replace("crates/model", "crates/*", 1))
        extra = self.repo / "crates/extra.member"
        extra.mkdir()
        (extra / "Cargo.toml").write_text('[package]\nname = "extra"\nversion = "0.2.0"\n')
        self.git("add", "Cargo.toml", "crates")
        self.git("commit", "-m", "build: add a member")
        result = self.ci({"pull_request": {
            "head": {"sha": base, "ref": "feat/help", "repo": {"id": 1}},
            "base": {"sha": base, "repo": {"id": 1}},
            "title": "build: add a member",
        }}, reject=True)
        self.assertIn("workspace Cargo.toml version", result.stderr)

    def test_malformed_member_is_rejected_without_printing_its_contents(self):
        self.commit_workspace()
        (self.repo / "crates/model/Cargo.toml").write_text("invalid-private-value")
        self.git("commit", "-am", "test: break member manifest")
        result = self.ci({"ref": "refs/heads/main", "before": "HEAD~1",
                          "after": "HEAD"}, reject=True)
        self.assertIn("Cannot resolve Cargo.toml", result.stderr)
        self.assertNotIn("invalid-private-value", result.stderr)

    def test_main_checks_root_version_even_when_members_agree(self):
        self.commit_workspace(app="0.2.0", core="0.2.0")
        result = self.ci({"ref": "refs/heads/main", "before": "HEAD~1",
                          "after": "HEAD"}, reject=True)
        self.assertIn("workspace Cargo.toml version", result.stderr)

    def test_workspace_release_rejects_wrong_tag(self):
        self.commit_workspace()
        self.git("tag", "-a", "v0.2.0", "-m", "Release")
        result = self.git("push", "origin", "refs/tags/v0.2.0", reject=True)
        self.assertIn("tagged Cargo.toml version", result.stderr)

    def test_release_uses_tagged_manifest_and_protects_published_tag(self):
        ref = "refs/tags/v0.1.0"
        self.git("tag", "-a", "v0.1.0", "-m", "Release v0.1.0", "origin/main")
        (self.repo / "Cargo.toml").write_text("uncommitted edits")
        self.git("push", "origin", ref)
        renamed = self.git("push", "origin", ref + ":refs/tags/v0.1.1", reject=True)
        self.assertIn("must name the release", renamed.stderr)
        self.git("push", "origin", "--delete", ref, reject=True)
        self.git("tag", "-f", "-a", "v0.1.0", "-m", "Replacement")
        self.git("push", "origin", "+" + ref, reject=True)

    def test_release_requires_annotated_stable_version_on_main(self):
        self.git("commit", "--allow-empty", "-m", "feat: add help")
        for tag, target, error in (
            ("v0.1.0", "HEAD", "main branch"),
            ("v0.2.0", "origin/main", "Cargo.toml version"),
            ("v0.1.0-rc.1", "origin/main", "vX.Y.Z"),
            ("v0.01.0", "origin/main", "vX.Y.Z"),
        ):
            with self.subTest(tag=tag):
                self.git("tag", "-a", tag, "-m", "Release", target)
                rejection = self.git("push", "origin", "refs/tags/" + tag, reject=True)
                self.assertIn(error, rejection.stderr)
        self.git("tag", "-f", "v0.1.0", "origin/main")
        rejection = self.git("push", "origin", "refs/tags/v0.1.0", reject=True)
        self.assertIn("annotated release tag", rejection.stderr)

    def test_ci_matches_release_to_event_and_rejects_replacement(self):
        self.git("tag", "-a", "v0.1.0", "-m", "Release v0.1.0")
        oid = self.git("rev-parse", "v0.1.0").stdout.strip()
        commit = self.git("rev-parse", "HEAD").stdout.strip()
        event = {"ref": "refs/tags/v0.1.0", "before": "0" * len(oid),
                 "after": oid, "deleted": False}
        self.ci(event)
        self.ci(dict(event, after=commit))
        self.ci(dict(event, after="1" * len(oid)), reject=True)
        self.ci(dict(event, before=oid), reject=True)
        self.ci(dict(event, before=oid, deleted=True), reject=True)

    def test_rejects_deleted_research_in_new_branch_and_tag_history(self):
        path = "docs/research/note.md"
        self.stage(path)
        self.git("commit", "--no-verify", "-m", "docs: add notes")
        self.git("rm", "--", path)
        self.git("commit", "--no-verify", "-m", "docs: remove notes")
        self.git("tag", "lightweight")
        self.git("tag", "-a", "annotated", "-m", "Snapshot")
        for ref in ("feat/help", "refs/tags/lightweight", "refs/tags/annotated"):
            with self.subTest(ref=ref):
                rejection = self.git("push", "origin", ref, reject=True)
                self.assertIn("Local-only path", rejection.stderr)


if __name__ == "__main__":
    unittest.main()
