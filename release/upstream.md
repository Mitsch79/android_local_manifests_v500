# Checking the Android forks against LineageOS 21

Use this check before integrating a new platform revision or security release.
It reads a stock manifest and the committed history in the corresponding fork
worktrees. It never fetches objects, switches branches, writes an index, merges
changes or publishes anything. Python 3.9 or newer and Git 2.30 or newer are
sufficient.

## Quick check on GitHub

Run `python3 -B release/check-github.py` from the manifest repository with the GitHub CLI authenticated. This reads the public GitHub comparison for each of the ten LineageOS forks, including `frameworks/av`. It reports incoming commits and the number of files changed on both sides since the common ancestor. Use `--json` for the file names. A truncated file list gives an unknown count. Disjoint paths can still interact at runtime. Exit status 0 means no incoming commits in these ten comparisons, 1 means available updates and 2 means incomplete data.

The GitHub comparison follows the moving `lineage-21.0` branches. It excludes AOSP tags, device repositories, vendor code, the kernel and projects inherited directly from the platform. For a reproducible check use a resolved stock release manifest and the local commit history below.

## Inputs

1. Use a separate, trusted LineageOS 21 checkout at the intended release.
   Keep the V500 local manifest out of this checkout. From its root, save the
   resolved revisions with `repo manifest -r -o "$STOCK_XML"`. Set
   `STOCK_XML` to an absolute file name accessible in both checkouts.
2. In the V500 checkout, make the candidate stock commits and their history
   available in each affected Git repository using your normal source sync
   process. Retain the V500 fork as a configured GitHub remote. An additional
   upstream remote can coexist with it. A branch name alone does not establish
   that a stock revision has been integrated.
3. Run the checker from the root of this manifest repository. Set
   `V500_TOP` to the root of the V500 Android checkout.

```sh
python3 -B release/check-upstream.py --manifest "$STOCK_XML" --android-top "$V500_TOP"
python3 -B release/test-upstream.py -v
```

The standard run checks the eleven required Android platform forks listed in
[upstream.json](upstream.json). Include the optional composer only when the
test checkout uses the V500 fork at `external/drm_hwcomposer`. The tests create
temporary repositories and use no external services.

## Interpreting the report

The recorded `base` is an upstream commit. The `target` is the exact stock
commit from the supplied manifest. The local `head` may include later device
work. The checker verifies the manifest project path, name, remote alias and
fetch location, including the default GitHub remote. LineageOS commonly
expresses the GitHub location as `..`, relative to the manifest repository.
The XML alone cannot authenticate that origin. The local worktree must have
a configured GitHub fetch URL for the recorded Mitsch79 project over HTTPS or
SSH. A matching remote is an identity check on the configuration, not proof
of the provenance of every commit.

| Exit | Result | Action |
|---|---|---|
| 0 | All selected targets are `integrated` | Each stock commit is an ancestor of the corresponding fork HEAD or equals it. Run the normal build and regression checks. |
| 1 | At least one `update-available`, all other results integrated | Review and merge those exact stock commits on integration branches. Repeat the check before promoting the branches. |
| 2 | `fork-diverged`, `upstream-diverged` or `older-target` | Check the release, branch and common baseline before proceeding. |
| 2 | `missing-object`, `shallow-history`, `partial-clone` or `history-unavailable` | Supply complete local commit history. The tool does not infer a missing update from a truncated history. |
| 2 | Missing projects, source mismatch, wrong fork, unresolved revision or invalid input | Compare the project map with the stock release and the effective V500 manifest. |

A shallow checkout can still prove positive ancestry. The report marks it
as shallow and treats negative ancestry as inconclusive. Promisor repositories
are rejected to avoid implicit downloads. A status of 2 takes precedence over
1. The JSON form emits an array of per-project results or an error object if
the inputs cannot be read.

## Maintaining the baseline

For example, in the standalone `android_frameworks_native` checkout, add `https://github.com/LineageOS/android_frameworks_native.git` as `upstream` once if it is missing. Fetch `lineage-21.0`, then merge the reviewed stock commit on a branch based on the V500 `lineage-21.0` tip. For AOSP use the original repository under `https://android.googlesource.com/` and the revision supplied by the stock manifest. Keep each complete project and its normal history. Keep local topic branches and any uncommitted edits separate from a release checkout.

Run the regression checks in that checkout before submitting the merge. From the manifest repository, the following command checks the effective V500 manifest, runs the native framework tests and verifies the regular fork histories. The optional `--composer` argument also runs host tests from a separate composer worktree. It leaves the regular checkout on the AOSP composer.

```sh
python3 -B release/test-v500.py --android-top "$V500_TOP" --stock-manifest "$STOCK_XML" --composer "$COMPOSER"
```

For a separate [H92 test checkout](../README.md#optional-h92-composer-experiment), set `V500_TEST_TOP` to its root. The explicit `--include-hwc` option checks both manifest files together, runs the tests in the selected composer and includes its history in the comparison. The normal release checks reject this configuration.

```sh
python3 -B release/test-v500.py --android-top "$V500_TEST_TOP" --stock-manifest "$STOCK_XML" --include-hwc
```

For the release build keep the regular AOSP composer and run the normal V500 build and device checks. Confirm the full ARM build, cold boot, recovery, video timing and buffer release on the target hardware. Record outstanding results and verify the original partitions when returning test hardware.

Keep changes in the normal history of each complete fork. Merge the reviewed
upstream revisions into those forks and resolve conflicts there. New commits
on top of an integrated revision need no checker changes. After review and
validation, record the accepted upstream commit for each fork as its new
`base` and save a resolved V500 manifest alongside the release evidence.
Advancing this lower bound lets the next audit identify older stock revisions.

This is a commit ancestry check. Cherry-picking equivalent changes does not
preserve that ancestry. Reverting an inherited change can leave its commit
reachable. Review the effective source, the rest of the stock manifest,
kernel and vendor changes, and the release's security coverage separately.
The checker does not inspect working tree edits or certify a security patch
level.
