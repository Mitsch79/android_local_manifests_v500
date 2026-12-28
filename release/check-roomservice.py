#!/usr/bin/env python3
"""Check V500 forks before the build. The upstream platform stays under LineageOS control."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "lineage-21.0"
REMOTE = "v500-github"
URL = "https://github.com/Mitsch79"
HWC = "external/drm_hwcomposer"


def inventory():
    active = json.loads((ROOT / "release/upstream.json").read_text(encoding="utf-8"))
    required = {r["path"]: r["fork"] for r in active}
    if len(active) != 11 or len(required) != 11 or HWC in required or "frameworks/av" not in required:
        raise ValueError("Expected eleven platform forks and the original AOSP composer")
    for kind in ("device", "vendor", "kernel"):
        required[f"{kind}/lge/v500"] = f"android_{kind}_lge_v500"
    return required, {r["name"] for r in active}


def check(document, resolved=False):
    remotes = {e.get("name"): e.get("fetch", "").rstrip("/")
               for e in document.findall("remote")}
    if remotes.get(REMOTE) != URL or len(remotes) != len(document.findall("remote")):
        raise ValueError("Missing or unexpected V500 source remote")
    required, replaces = inventory()
    if not resolved:
        removed = [r.get("name") for r in document.findall("remove-project")]
        if set(removed) != replaces or len(removed) != len(replaces):
            raise ValueError("Each platform replacement must remove its upstream project once")
    else:
        composer = [p for p in document.iter("project")
                    if p.get("path", p.get("name")) == HWC or p.get("name") == "platform/" + HWC]
        if (len(composer) != 1 or composer[0].get("path") != HWC
                or composer[0].get("name") != "platform/" + HWC
                or composer[0].get("remote") != "aosp"
                or remotes.get("aosp") != "https://android.googlesource.com"):
            raise ValueError("The checkout requires the original AOSP composer")
        # Repo may inherit the release tag from the AOSP remote.
        revision = composer[0].get("revision") or document.find("./remote[@name='aosp']").get("revision")
        if not re.fullmatch(r"(?:refs/tags/)?android-14\.0\.0_r[0-9]+|[0-9a-f]{40}", revision or ""):
            raise ValueError("Expected the Android 14 release tag or resolved AOSP composer revision")
        for path in required:
            if sum(p.get("path", p.get("name")) == path for p in document.iter("project")) != 1:
                raise ValueError(f"Expected a single project at {path}")
    if not resolved and any(e.tag not in ("remote", "project", "remove-project")
                            for e in document):
        raise ValueError("Roomservice must declare its projects directly")
    names = set()
    projects = {}
    for p in document.iter("project"):
        remote, name = p.get("remote"), p.get("name", "")
        if resolved and remote != REMOTE and remotes.get(remote) != URL:
            if not name.startswith("Mitsch79/"):
                continue
        path = p.get("path", name)
        key = name.removesuffix(".git").casefold()
        if not name or not path or key in names or path in projects:
            raise ValueError(f"Duplicate or empty V500 project {name!r} at {path!r}")
        if remote != REMOTE or p.get("revision") not in (BRANCH, "refs/heads/" + BRANCH):
            raise ValueError(f"{name} must use {REMOTE} on {BRANCH}")
        for attr in ("upstream", "dest-branch"):
            if p.get(attr, BRANCH) not in (BRANCH, "refs/heads/" + BRANCH):
                raise ValueError(f"{name} has a different {attr}")
        projects[path] = name
        names.add(key)
    if projects.get("kernel/lge/v500") != "android_kernel_lge_v500":
        raise ValueError("The complete V500 kernel must be checked out at kernel/lge/v500")
    if set(projects).intersection({"kernel/lge/v500-port", "kernel/google/android14-6.1"}):
        raise ValueError("Unneeded second V500 kernel checkout")
    if projects != required:
        raise ValueError("V500 path or project name differs from the release inventory")
    return projects


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--android-top", type=Path)
    args = parser.parse_args()
    expected = check(ET.parse(ROOT / "roomservice.xml").getroot())
    if args.android_top:
        top = args.android_top.resolve()
        raw = subprocess.check_output([sys.executable, ".repo/repo/repo", "manifest"], cwd=top)
        if check(ET.fromstring(raw), resolved=True) != expected:
            raise ValueError("Effective V500 project list differs from roomservice.xml")
        for path, name in expected.items():
            repo = top / path
            # repo sync usually leaves a detached HEAD at the exact branch tip.
            branch = subprocess.check_output(
                ["git", "-C", repo, "branch", "--show-current"], text=True).strip()
            if branch and branch != BRANCH:
                raise ValueError(f"{name} is checked out on {branch}")
            if not branch:
                tip = f"refs/remotes/{REMOTE}/{BRANCH}"
                head = subprocess.check_output(
                    ["git", "-C", repo, "rev-parse", "HEAD", tip], text=True).split()
                if len(head) != 2 or head[0] != head[1]:
                    raise ValueError(f"{name} is detached from {tip}")
    print(f"V500 roomservice verified: {len(expected)} unique projects on {BRANCH}")


if __name__ == "__main__":
    main()
