#!/usr/bin/env python3
"""Recreate the platform commits used by the physical V500 product build."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


PATCHES = Path(__file__).resolve().parent / "patches"
REVISIONS = {
    "frameworks/base": ("631771503aae14fe05f40bc0e4b850548bc39aa5", "9ee98bce15a114861fdd9b7946871d4ddc0f9d27"),
    "hardware/interfaces": ("3ba9400807f759bb405b2292766bb3aff0c8d27c", "891cb5ada477cca6335efa2b93798e9167dad7e2"),
    "external/v4l2_codec2": ("56e8276bb0d187a7765566388a66d7116d92bfd1", "d5af7d69a4deda0bdb20acee0a0558cdd07c1adb"),
}


def git(repo, *args, data=None, env=None):
    return subprocess.check_output(["git", "-C", repo, *args], input=data, env=env)


def reconstruct(repo, project, base, target):
    # Build objects in a temporary index before changing any working tree.
    with tempfile.TemporaryDirectory() as directory:
        temp = Path(directory)
        env = dict(os.environ, GIT_INDEX_FILE=str(temp / "index"))
        git(repo, "read-tree", base, env=env)
        parent = base
        for patch in sorted((PATCHES / project.replace("/", "-")).glob("*.patch")):
            mail = patch.read_bytes()
            expected = mail.splitlines()[0].split()[1].decode("ascii")
            message, diff = temp / "message", temp / "diff"
            info = git(repo, "mailinfo", "-u", message, diff, data=mail)
            fields = dict(line.split(": ", 1) for line in info.decode().splitlines() if line)
            git(repo, "-c", "apply.ignoreWhitespace=no", "apply", "--cached", "--whitespace=nowarn", diff, env=env)
            tree = git(repo, "write-tree", env=env).decode().strip()
            for role in ("AUTHOR", "COMMITTER"):
                for key, field in (("NAME", "Author"), ("EMAIL", "Email"), ("DATE", "Date")):
                    env[f"GIT_{role}_{key}"] = fields[field]
            body = message.read_bytes()
            text = fields["Subject"].encode() + b"\n" + (b"\n" + body if body else b"")
            parent = git(repo, "-c", "commit.gpgSign=false", "commit-tree", tree, "-p", parent,
                         data=text, env=env).decode().strip()
            if parent != expected:
                raise ValueError(f"{patch.name}: expected {expected}, reconstructed {parent}")
        if parent != target:
            raise ValueError(f"{project}: incomplete patch series")


def prepare(top):
    pending = []
    for project, (base, target) in REVISIONS.items():
        repo = top / project
        if Path(git(repo, "rev-parse", "--show-toplevel").decode().strip()).resolve() != repo.resolve():
            raise ValueError(f"{project}: missing checkout")
        git(repo, "diff", "--quiet", "HEAD", "--")
        git(repo, "diff", "--cached", "--quiet", "HEAD", "--")
        head = git(repo, "rev-parse", "HEAD").decode().strip()
        if head == target:
            continue
        if head != base:
            raise ValueError(f"{project}: expected {base} or {target}, found {head}")
        reconstruct(repo, project, base, target)
        pending.append((repo, target))
    for repo, target in pending:
        git(repo, "checkout", "--quiet", "--no-overwrite-ignore", "--detach", target)
    for project, (_, target) in REVISIONS.items():
        if git(top / project, "rev-parse", "HEAD").decode().strip() != target:
            raise ValueError(f"{project}: checkout verification failed")
        print(f"{project} {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("android_top", nargs="?", type=Path, default=Path.cwd())
    prepare(parser.parse_args().android_top.resolve())
