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
        self.env.update(HOME=str(home), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

        scripts = self.repo / "scripts"
        scripts.mkdir()
        for script in (ROOT / "scripts").glob("*.py"):
            shutil.copy2(script, scripts)
        shutil.copy2(ROOT / ".gitignore", self.repo)

        self.git("init", "-b", "main")
        self.git("config", "user.name", "Hook Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("init", "--bare", "-b", "main", str(home / "remote.git"))
        self.git("remote", "add", "origin", str(home / "remote.git"))
        self.git("add", "scripts", ".gitignore")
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

    def test_ci_validates_pr_title_and_history(self):
        event = self.repo / "event.json"
        self.env["GITHUB_EVENT_PATH"] = str(event)
        base = self.git("rev-parse", "main").stdout.strip()

        def check(title, reject):
            head = self.git("rev-parse", "HEAD").stdout.strip()
            event.write_text(json.dumps({"pull_request": {
                "head": {"sha": head}, "base": {"sha": base}, "title": title
            }}))
            self.command(sys.executable, "scripts/policy.py", "ci", reject=reject)

        self.stage("docs/research.md")
        self.git("commit", "-m", "docs: explain the policy")
        check("docs: explain the policy", False)
        check("invalid title", True)
        self.stage("research/private.txt")
        self.git("commit", "--no-verify", "-m", "docs: add notes")
        self.git("rm", "--", "research/private.txt")
        self.git("commit", "-m", "docs: remove notes")
        check("docs: explain the policy", True)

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

    def test_checks_tag_message_even_on_clean_history(self):
        self.git("tag", "-a", "clean", "-m", "Release candidate")
        self.git("push", "origin", "refs/tags/clean")
        self.git("tag", "-a", "unsafe", "-m", "-----BEGIN " + "PRIVATE KEY-----")
        result = self.git("push", "origin", "refs/tags/unsafe", reject=True)
        self.assertIn("Possible credential in tag annotation", result.stderr)

    def test_rejects_deleted_research_in_new_branch_and_tag_history(self):
        path = "docs/research/note.md"
        self.stage(path)
        self.git("commit", "--no-verify", "-m", "docs: add notes")
        self.git("rm", "--", path)
        self.git("commit", "--no-verify", "-m", "docs: remove notes")
        self.git("push", "origin", "feat/help", reject=True)
        self.git("tag", "v0.1.0")
        self.git("tag", "-a", "v0.1.1", "-m", "Release v0.1.1")
        for tag in ("v0.1.0", "v0.1.1"):
            with self.subTest(tag=tag):
                self.git("push", "origin", f"refs/tags/{tag}", reject=True)


if __name__ == "__main__":
    unittest.main()
