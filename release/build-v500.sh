#!/usr/bin/env bash
# From the synced Android root, run:
# V500_PERIPHERAL_FIRMWARE_DIR=/path/to/firmware bash .repo/manifests/release/build-v500.sh
# The input layout and hashes are in kernel/lge/v500-port/product/peripheral-firmware.sha256.
set -eo pipefail
top=$(pwd -P)
release=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
port="$top/kernel/lge/v500-port/product"
test -f build/envsetup.sh
python3 "$release/prepare-platform.py" "$top"

args=(--android-top "$top")
if [[ -n ${V500_PERIPHERAL_FIRMWARE_DIR:-} ]]; then
    args+=(--peripheral-firmware-dir "$V500_PERIPHERAL_FIRMWARE_DIR")
fi
if [[ -n ${V500_ADRENO_FIRMWARE_DIR:-} ]]; then
    args+=(--firmware-dir "$V500_ADRENO_FIRMWARE_DIR")
fi
python3 "$port/prepare-kernel.py" "${args[@]}"
bash vendor/lge/v500/prepare-v500-vendor.sh "$top"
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
