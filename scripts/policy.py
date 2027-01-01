"""Repository checks shared by the installed Git hooks and GitHub Actions."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


TYPES = r"(feat|fix|refactor|perf|docs|test|build|ci|chore|revert)"
SUBJECT = re.compile(TYPES + r"(\([a-z0-9][a-z0-9._/-]*\))?!?: \S.*")
BRANCH = re.compile(TYPES + r"/[a-z0-9]+(-[a-z0-9]+)*")
NUMBER = r"(?:0|[1-9][0-9]*)"
RELEASE_TAG = re.compile(rf"v{NUMBER}\.{NUMBER}\.{NUMBER}")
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


def check_branch(name):
    if not BRANCH.fullmatch(name):
        sys.exit("Use a branch like 'fix/parse-input' with a commit type and lowercase slug.")


def is_ancestor(older, newer):
    return subprocess.run(
        ["git", "merge-base", "--is-ancestor", older, newer], stderr=subprocess.DEVNULL
    ).returncode == 0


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


def check_history(head, base=None, *, main=False):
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
        commit = git("cat-file", "commit", sha)
        if re.search(SECRET.encode(), commit):
            sys.exit(f"Possible credential in commit message {sha}.")
        if main:
            # The GitHub-generated PR number is outside the title's budget.
            subject = commit.partition(b"\n\n")[2].partition(b"\n")[0].decode()
            check_subject(re.sub(r" \(#[0-9]+\)$", "", subject))
        check_snapshot(sha)


def package_version(commit):
    # Parse the tagged manifest with Cargo, even on Python versions without tomllib.
    # An empty target suffices for metadata in this single-package repository.
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "Cargo.toml").write_bytes(git("cat-file", "blob", f"{commit}:Cargo.toml"))
        (root / "src").mkdir()
        (root / "src/main.rs").touch()
        metadata = subprocess.check_output(
            ["cargo", "metadata", "--format-version", "1", "--no-deps", "--frozen"],
            cwd=root,
        )
        package, = json.loads(metadata)["packages"]
        return package["version"]


def check_release(ref, oid, remote):
    name = ref.removeprefix("refs/tags/")
    if not RELEASE_TAG.fullmatch(name):
        sys.exit("Use vX.Y.Z for a stable release tag.")
    if git("cat-file", "-t", oid).strip() != b"tag":
        sys.exit("Use an annotated release tag.")
    headers = git("cat-file", "tag", oid).splitlines()
    if headers[1:3] != [b"type commit", b"tag " + name.encode()]:
        sys.exit("The annotated tag must name the release and point directly to a commit.")
    commit = headers[0].split()[1].decode()
    if not is_ancestor(commit, f"refs/remotes/{remote}/main"):
        sys.exit("Fetch the named remote and tag a commit on its main branch.")
    if name != "v" + package_version(commit):
        sys.exit("Release tag does not match the tagged Cargo.toml version.")
    return commit


def require_new_tag(before, deleted):
    if before.strip("0") or deleted:
        sys.exit("Do not move or delete a published release tag.")


def check_push(remote):
    for line in sys.stdin:
        # Git separates fields with ASCII spaces. Other whitespace can occur in refs.
        _, head, target, base = line.rstrip("\n").split(" ")
        if re.search(SECRET, target):
            sys.exit("Possible credential in remote ref name.")
        if target == "refs/heads/main":
            sys.exit("Use a pull request to update main.")
        release = target.startswith("refs/tags/v")
        deleted = not head.strip("0")
        if release:
            require_new_tag(base, deleted)
        if deleted:
            continue
        if target.startswith("refs/heads/"):
            check_branch(target.removeprefix("refs/heads/"))
            if base.strip("0") and not is_ancestor(base, head):
                sys.exit("Only fast-forward pushes are allowed. Fetch and integrate the branch.")
        check_history(head, base)
        if release:
            check_release(target, head, remote)


def check_ci():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    if "pull_request" in event:
        pr = event["pull_request"]
        check_subject(pr["title"])
        if pr["head"]["repo"]["id"] == pr["base"]["repo"]["id"]:
            check_branch(pr["head"]["ref"])
        check_history(pr["head"]["sha"], pr["base"]["sha"])
        # Include GitHub's prospective merge result.
        check_snapshot("HEAD")
    elif event["ref"] == "refs/heads/main":
        check_history(event["after"], event["before"], main=True)
    elif event["ref"].startswith("refs/tags/v"):
        require_new_tag(event["before"], event["deleted"])
        oid = git("rev-parse", "--verify", event["ref"]).strip().decode()
        commit = check_release(event["ref"], oid, "origin")
        if event["after"] not in (oid, commit):
            sys.exit("The fetched release tag differs from the push event.")
        check_history(oid)
    else:
        sys.exit("Unexpected ref for repository checks.")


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
        check_push(sys.argv[2])
    elif mode == "ci":
        check_ci()
    else:
        sys.exit("Expected pre-commit, commit-msg, pre-push, or ci.")
