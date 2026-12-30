"""Repository checks shared by the installed Git hooks and GitHub Actions."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys


SUBJECT = re.compile(
    r"(feat|fix|refactor|perf|docs|test|build|ci|chore|revert)"
    r"(\([a-z0-9][a-z0-9._/-]*\))?!?: \S.*"
)
# Keep these patterns compatible with both Python and Git's extended regexes.
# They catch a few common accidents, not every kind of credential.
SECRET = (
    r"-----BEGIN ([A-Z0-9 ]+ )?PRIVATE KEY-----"
    r"|gh[pousr]_[0-9a-zA-Z]{36,}"
    r"|github_pat_[0-9a-zA-Z_]{80,}"
    r"|AKIA[0-9A-Z]{16}"
)


def git(*args):
    return subprocess.check_output(["git", *args])


def check_subject(title):
    if len(title) > 72 or not SUBJECT.fullmatch(title) or title != title.strip():
        sys.exit("Use a Conventional Commit title of at most 72 characters, "
                 "e.g. 'fix(cli): reject empty input'.")
    if re.search(SECRET, title):
        sys.exit("Possible credential in title.")


def check_snapshot(revision=None):
    if revision is None:
        paths = git("ls-files", "--cached", "-z")
        source = ["--cached"]
    else:
        paths = git("ls-tree", "-rz", "--name-only", revision)
        source = [revision]

    for path in paths.split(b"\0"):
        name = path.lower().split(b"/")
        if re.search(SECRET.encode(), path):
            sys.exit(f"Possible credential in filename in {revision or 'index'}.")
        if (
            name[0] in (b"research", b"target")
            or name[:2] == [b"docs", b"research"]
            or b".ds_store" in name
            or any((p == b".env" or p.startswith(b".env.")) and p != b".env.example"
                   for p in name)
        ):
            sys.exit(f"Local-only path in {revision or 'index'}: {path!r}")

    result = subprocess.run(
        ["git", "grep", "--no-textconv", "-q", "-E", "-e", SECRET, *source, "--"]
    )
    if result.returncode == 0:
        sys.exit(f"Possible credential in {revision or 'index'}. Inspect it locally.")
    if result.returncode != 1:
        sys.exit("Could not scan the Git snapshot.")


def check_history(head, base=None):
    # Annotated tags can carry a message even when the commit is clean.
    while git("cat-file", "-t", head).strip() == b"tag":
        tag = git("cat-file", "tag", head)
        if re.search(SECRET.encode(), tag):
            sys.exit("Possible credential in tag annotation.")
        head = tag.splitlines()[0].split()[1].decode()
    tip = git("rev-parse", "--verify", head + "^{commit}").strip().decode()
    revisions = [tip]
    # A new ref may have no trustworthy remote baseline.
    if base and base.strip("0"):
        revisions.append("^" + base + "^{commit}")
    for sha in git("rev-list", *revisions).decode().splitlines():
        if re.search(SECRET.encode(), git("cat-file", "commit", sha)):
            sys.exit(f"Possible credential in commit message {sha}.")
        check_snapshot(sha)


def check_push():
    for line in sys.stdin.buffer:
        _, head, target, base = line.split()
        if re.search(SECRET.encode(), target):
            sys.exit("Possible credential in remote ref name.")
        if target == b"refs/heads/main":
            sys.exit("Use a pull request to update main.")
        if head.strip(b"0"):
            check_history(head.decode(), base.decode())


def check_ci():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    if "pull_request" in event:
        pr = event["pull_request"]
        check_subject(pr["title"])
        check_history(pr["head"]["sha"], pr["base"]["sha"])
        # Include GitHub's prospective merge result.
        check_snapshot("HEAD")
    else:
        check_history(event["after"], event["before"])


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "pre-commit":
        check_snapshot()
    elif mode == "commit-msg":
        message = Path(sys.argv[2]).read_text()
        check_subject(message.partition("\n")[0])
        if re.search(SECRET, message):
            sys.exit("Possible credential in commit message.")
    elif mode == "pre-push":
        check_push()
    elif mode == "ci":
        check_ci()
    else:
        sys.exit("Expected pre-commit, commit-msg, pre-push, or ci.")
