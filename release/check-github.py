#!/usr/bin/env python3
"""Read-only preview of commits missing from public LineageOS 21 forks."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BRANCH = "lineage-21.0"


def compare(project, sides):
    result = subprocess.run(
        ["gh", "api", "--hostname", "github.com", "--method", "GET",
         f"repos/Mitsch79/{project}/compare/{sides}"],
        capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        raise ValueError(f"GitHub comparison unavailable for {project}")
    return json.loads(result.stdout)


def commit(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{40}", value):
        raise ValueError("Invalid commit ID")
    return value


def files(diff):
    # The GitHub compare response can truncate large file lists.
    items = diff.get("files")
    if not isinstance(items, list) or len(items) >= 300:
        return None
    return {f[key] for f in items for key in ("filename", "previous_filename") if key in f}


def preview(row, read=compare):
    project = row["fork"]
    if not re.fullmatch(r"android_[A-Za-z0-9_]+", project) or row["name"] != "LineageOS/" + project:
        raise ValueError("Unexpected fork identity")
    diff = read(project, f"{BRANCH}...LineageOS:{BRANCH}")
    fork = commit(diff["base_commit"]["sha"])
    base = commit(diff["merge_base_commit"]["sha"])
    n = diff["ahead_by"]
    if not isinstance(n, int) or n < 0:
        raise ValueError("Invalid comparison")
    result = dict(path=row["path"], fork=fork, common=base, missing=n, local=diff["behind_by"])
    if n:
        stock = files(diff)
        own = files(read(project, f"{base}...{fork}"))
        result["shared_paths"] = sorted(stock & own) if stock is not None and own is not None else None
        result["url"] = f"https://github.com/Mitsch79/{project}/compare/{BRANCH}...LineageOS:{BRANCH}"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    rows = json.loads((HERE / "upstream.json").read_text(encoding="utf-8"))
    results = []
    for row in rows:
        if row["remote"] != "github":
            continue
        try:
            results.append(preview(row))
        except (OSError, KeyError, TypeError, ValueError) as error:
            results.append(dict(path=row["path"], error=type(error).__name__))
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print("LineageOS 21 forks only. Check AOSP tags and the full release separately.")
        for r in results:
            if "error" in r:
                print(r["path"], "unavailable", r["error"])
                continue
            print(r["path"], "missing", r["missing"], "local", r["local"])
            if r["missing"]:
                paths = r["shared_paths"]
                print("  shared paths", "unknown" if paths is None else len(paths), r["url"])
    if any("error" in r for r in results) or len(results) != 10:
        return 2
    return int(any(r["missing"] for r in results))


if __name__ == "__main__":
    sys.exit(main())
