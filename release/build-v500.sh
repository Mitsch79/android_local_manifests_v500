#!/usr/bin/env bash
# Optional shortcut from the Android source root. The standard m command
# builds the same targets after lunch without this script.
set -eo pipefail
test -f build/envsetup.sh
python3 "$(dirname "$0")/check-roomservice.py" --android-top "$PWD"
source build/envsetup.sh
lunch lineage_v500_product-ap2a-userdebug

# Lineage's build-manifest rule has no dependencies on the Git checkouts.
# Refresh its generated file if this output directory holds an older build.
intermediate="$ANDROID_PRODUCT_OUT/obj/ETC/build-manifest_intermediates/build-manifest.xml"
if [[ -f "$intermediate" ]]; then
    expected=$(mktemp)
    trap 'rm -f -- "$expected"' EXIT
    python3 .repo/repo/repo manifest -r | grep -v 'proprietary_' > "$expected"
    if ! cmp -s "$expected" "$intermediate"; then
        unlink "$intermediate"
    fi
fi
if [[ $# == 0 ]]; then set -- bootimage systemimage; fi
m "$@"
