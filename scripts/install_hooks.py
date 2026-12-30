"""Install a reviewed copy of the policy into this clone's Git hooks."""

from pathlib import Path
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def install():
    root = Path(__file__).resolve().parents[1]
    if Path(git("rev-parse", "--show-toplevel")).resolve() != root:
        sys.exit("Run this installer from the lazyx checkout.")
    if subprocess.run(["git", "config", "--get", "core.hooksPath"]).returncode != 1:
        sys.exit("Custom core.hooksPath detected. Leave it in place and integrate manually.")

    hooks = Path(git("rev-parse", "--git-path", "hooks"))
    hooks.mkdir(exist_ok=True)
    # Keep execution independent of the current checkout, including in worktrees.
    marker = "# Installed by lazyx scripts/install_hooks.py\n"
    policy = (root / "scripts" / "policy.py").read_text()
    files = {"lazyx_policy.py": marker + policy}
    for hook in ("pre-commit", "commit-msg", "pre-push"):
        files[hook] = (
            "#!/bin/sh\n" + marker
            + f'exec python3 -I "$(dirname "$0")/lazyx_policy.py" {hook} "$@"\n'
        )
    for name in files:
        dest = hooks / name
        if dest.is_symlink() or (dest.exists() and marker not in dest.read_text().splitlines(True)[:2]):
            sys.exit(f"Refusing to overwrite an existing Git hook: {dest}")
    for name, content in files.items():
        dest = hooks / name
        dest.write_text(content)
        dest.chmod(0o755 if name != "lazyx_policy.py" else 0o644)
    print(f"Installed lazyx hooks in {hooks}. Rerun after reviewing policy updates.")


if __name__ == "__main__":
    install()
