#!/usr/bin/env python3
"""Compare a resolved stock manifest to the committed history in V500 forks."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
HWC = "external/drm_hwcomposer"
OID = re.compile(r"[0-9a-f]{40}")
FETCH = {"github": {"..", "https://github.com"}, "aosp": {"https://android.googlesource.com"}}
ENV = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
ENV.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
           GIT_TERMINAL_PROMPT="0", GIT_ALLOW_PROTOCOL="", GIT_CONFIG_GLOBAL=os.devnull,
           GIT_CONFIG_NOSYSTEM="1", LC_ALL="C")


class Problem(Exception):
    def __init__(self, status, detail):
        super().__init__(detail)
        self.status = status


def load_forks(include_hwc):
    rows = json.loads((HERE / "upstream.json").read_text(encoding="utf-8"))
    seen = set()
    for r in rows:
        path = r["path"]
        if (not re.fullmatch(r"[a-zA-Z0-9_]+(?:/[a-zA-Z0-9_]+)+", path) or path in seen
                or not OID.fullmatch(r["base"]) or r["fork"] != "android_" + path.replace("/", "_")
                or r.get("optional", False) is not (path == HWC)):
            raise ValueError("Invalid or duplicate fork entry")
        seen.add(path)
        aosp = path in (HWC, "external/v4l2_codec2")
        if (r["remote"] != ("aosp" if aosp else "github")
                or r["name"] != ("platform/" + path if aosp else "LineageOS/" + r["fork"])):
            raise ValueError("Invalid upstream identity for " + path)
    if not {HWC, "frameworks/av"} <= seen or len(seen) != 12:
        raise ValueError("Expected eleven mandatory forks including frameworks/av and one optional composer fork")
    return [r for r in rows if include_hwc or r["path"] != HWC]


def manifest(filename):
    root = ET.parse(filename).getroot()
    if (root.tag != "manifest" or len(root.findall("default")) > 1
            or any(root.find(k) is not None for k in ("include", "extend-project", "remove-project"))):
        raise ValueError("Supply the stock checkout's resolved repo manifest -r")
    remotes = {r.get("name"): r.get("fetch", "").rstrip("/") for r in root.findall("remote")}
    if len(remotes) != len(root.findall("remote")):
        raise ValueError("Duplicate manifest remote")
    default = root.find("default")
    projects = {}
    for p in root.findall("project"):
        path = p.get("path", p.get("name"))
        if not path or path in projects:
            raise ValueError("Missing or duplicate manifest path")
        projects[path] = (p.get("name"), p.get("remote", default.get("remote") if default is not None else None),
                          p.get("revision", ""))
    return projects, remotes


def git(repo, *args, allow_one=False):
    p = subprocess.run(["git", "-C", str(repo), *args], env=ENV, capture_output=True, text=True)
    if p.returncode == 1 and allow_one:
        return None
    if p.returncode:
        # Keep local paths and potentially authenticated remote URLs out of reports.
        raise Problem("history-unavailable", "Git could not read " + args[0])
    return p.stdout.strip()


def check_history(repo, row):
    if (not repo.is_dir() or not (repo / ".git").exists()
            or Path(git(repo, "rev-parse", "--show-toplevel")).resolve() != repo.resolve()):
        raise Problem("missing-project", "Expected a distinct Git worktree at this path")
    urls = git(repo, "config", "--local", "--no-includes", "--get-regexp",
               r"^remote\..*\.url$", allow_one=True) or ""
    suffix = "Mitsch79/" + row["fork"]
    prefixes = ("https://github.com/", "ssh://git@github.com/", "git@github.com:")
    allowed = {prefix + suffix + ext for prefix in prefixes for ext in ("", ".git")}
    if not any(s.partition(" ")[2].rstrip("/") in allowed for s in urls.splitlines()):
        raise Problem("wrong-fork", "No configured GitHub remote for " + suffix)
    row["shallow"] = git(repo, "rev-parse", "--is-shallow-repository") == "true"
    head = row["head"] = git(repo, "rev-parse", "--verify", "HEAD")
    if git(repo, "config", "--local", "--get-regexp", r"^(remote\..*\.promisor|extensions\.partialclone)$",
           allow_one=True) is not None:
        # Older Git may silently start a fetch when checking a missing commit.
        raise Problem("partial-clone", "Use a local checkout without a promisor remote")
    base, target = row["base"], row["target"]
    for field in ("base", "head", "target"):
        try:
            kind = git(repo, "cat-file", "-t", row[field])
        except Problem:
            raise Problem("missing-object", "Unavailable " + field + " commit") from None
        if kind != "commit":
            raise Problem("invalid-object", field + " is not a commit")

    def contains(ancestor, descendant):
        if ancestor == descendant:
            return True
        result = git(repo, "merge-base", "--is-ancestor", ancestor, descendant, allow_one=True)
        if result is None and row["shallow"]:
            raise Problem("shallow-history", "A shallow boundary may hide the ancestry")
        return result is not None

    if not contains(base, head):
        raise Problem("fork-diverged", "The fork lacks the recorded baseline")
    if not contains(base, target):
        if contains(target, base):
            raise Problem("older-target", "The stock revision predates the recorded baseline")
        raise Problem("upstream-diverged", "Stock history does not continue the recorded baseline")
    if contains(target, head):
        return "integrated", "The fork contains the exact stock revision"
    return "update-available", "The stock revision has not been merged into the fork"


def compare(row, projects, remotes, top):
    row = dict(row)
    path, remote = row["path"], row["remote"]
    try:
        if path not in projects:
            raise Problem("missing-upstream", "The stock manifest no longer contains this path")
        name, alias, revision = projects[path]
        if name != row["name"] or alias != remote or remotes.get(alias) not in FETCH[remote]:
            raise Problem("source-mismatch", "Check the upstream project name, remote and fetch URL")
        if not OID.fullmatch(revision):
            raise Problem("unresolved-target", "A full upstream commit ID is required")
        row["target"] = revision
        status, detail = check_history(top / path, row)
    except Problem as ex:
        status, detail = ex.status, str(ex)
    row.update(status=status, detail=detail)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="Stock repo manifest -r XML")
    parser.add_argument("--android-top", type=Path, required=True, help="V500 checkout root")
    parser.add_argument("--include-hwc", action="store_true", help="Also check the test composer fork")
    parser.add_argument("--json", action="store_true", help="Print the full comparison as JSON")
    args = parser.parse_args()
    try:
        projects, remotes = manifest(args.manifest)
        rows = [compare(r, projects, remotes, args.android_top) for r in load_forks(args.include_hwc)]
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError) as ex:
        message = "Cannot read manifest, fork list or Git environment: " + type(ex).__name__
        if args.json:
            print(json.dumps({"error": message}))
        else:
            print(message, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            extra = " [shallow]" if r.get("shallow") else ""
            print(f"{r['path']} {r['status']}{extra}  {r['detail']}")
            print("  base", r["base"], "target", r.get("target", "-"), "head", r.get("head", "-"))
    statuses = {r["status"] for r in rows}
    if statuses - {"integrated", "update-available"}:
        return 2
    return int("update-available" in statuses)


if __name__ == "__main__":
    sys.exit(main())
