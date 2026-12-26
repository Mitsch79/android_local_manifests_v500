#!/usr/bin/env python3
"""Run the manifest, source ancestry and component checks from one command."""
import argparse
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def run(script, *args):
    print("Checking", script.name, flush=True)
    subprocess.run([sys.executable, "-B", script, *args], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--android-top", type=Path, help="Synced V500 Android tree")
    parser.add_argument("--stock-manifest", type=Path, help="Stock repo manifest -r")
    parser.add_argument("--composer", type=Path, help="Separate experimental composer checkout")
    args = parser.parse_args()
    if args.stock_manifest and not args.android_top:
        parser.error("--stock-manifest requires --android-top")
    run(HERE / "check-roomservice.py")
    run(HERE / "test-roomservice.py")
    run(HERE / "test-upstream.py")
    run(HERE / "test-github.py")
    if args.android_top:
        top = args.android_top.resolve()
        run(HERE / "check-roomservice.py", "--android-top", top)
        run(top / "frameworks/native/services/surfaceflinger/tests/v500/test_display_stats.py")
    if args.composer:
        run(args.composer.resolve() / "tests/v500/test.py")
    if args.stock_manifest:
        run(HERE / "check-upstream.py", "--android-top", top,
            "--manifest", args.stock_manifest.resolve())
    else:
        print("No stock manifest supplied. Upstream inclusion has not been assessed.")


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
