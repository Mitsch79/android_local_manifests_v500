# LineageOS 21 sources for LG G Pad 8.3 Wi-Fi

[Roomservice](roomservice.xml) selects the integrated `lineage-21.0` branch once per V500 repository, including Trebuchet. Merge feature branches into that branch before using them in a build. The Android platform and the upstream Android Common Kernel retain their original revision pins.

The [V500 kernel comparison](Kernelvergleich.md) documents hardware support in LG firmware, LineageOS 14.1 and the 6.1 port, including which features depend on the build profile.

The [LineageOS 21 milestone plan](Meilensteine.md) defines the device acceptance criteria for M7–M12.

## Physical V500 product

The `release/pinned.xml` entry point includes the pinned platform, the ACK and the V500 branches. For the eMMC product
use `bash .repo/manifests/release/build-v500.sh -j12 bootimage systemimage`.
The device tree builds the early logo from the supplied image. The kernel
port selects LG Prima and includes the WCN3660 configuration at build time.
Provide the V30b files listed in `kernel/lge/v500-port/product/peripheral-firmware.sha256`
under `V500_PERIPHERAL_FIRMWARE_DIR`, including all three files in `wlan/prima`.
Existing prepared kernels are verified against the complete tree ID. Keep
an older prepared kernel separately when changing to a new kernel revision.

## Existing LineageOS 21 checkout

For an existing LineageOS 21 checkout, replace the old local overrides `v500.xml` and `v500-trebuchet.xml` with these two files. Keep only one copy of each override.

```sh
mkdir -p .repo/local_manifests
base=https://raw.githubusercontent.com/Mitsch79/android_local_manifests_v500/lineage-21.0
curl -fL "$base/roomservice.xml" -o .repo/local_manifests/roomservice.xml
curl -fL "$base/platform/android14-6.1.xml" -o .repo/local_manifests/android14-6.1.xml
repo sync -c
```

Use a clean checkout or back up existing local sources in those paths before syncing.

## V500 setup wizard

The wizard loads languages and time zones asynchronously, preserves navigation history and remembers selections when users revisit a page. SetupCompat carries the wizard brightness into the delegated lock screen and provides visible button feedback. The Settings fork lets users open developer options on builds without a Bluetooth adapter.

## Fresh checkout with pinned platform revisions

The build checks both the declared and resolved V500 projects via `release/check-roomservice.py`. Use `repo manifest -r -o source-manifest.xml` to archive exact inputs after a build. A fresh sync follows the published branch heads, so local commits must be published before another machine can retrieve them.

The V500 setup wizard can reuse OpenGL programs compiled on a training tablet with the same HWUI and Mesa build. To include them in the system image, follow the [device shader training instructions](https://github.com/Mitsch79/android_device_lge_v500/tree/lineage-21.0#precompile-the-setup-wizards-graphics-programs).

```sh
repo init -u https://github.com/Mitsch79/android_local_manifests_v500 -b lineage-21.0 -m release/pinned.xml --git-lfs
repo sync -c
bash vendor/lge/v500/prepare-v500-vendor.sh "$PWD"
source build/envsetup.sh
lunch lineage_v500-ap2a-userdebug
m systemimage vendorimage ramdisk
```

The [kernel branch](https://github.com/Mitsch79/android_kernel_lge_v500/tree/lineage-21.0) documents the additional boot-image inputs, toolchain and kernel build. Firmware and the device-specific reference boot image must be supplied locally.

### Verify the M6 graphics profile

In the same shell used for `lunch`, check the vendor properties in the built product.

```sh
grep -E '^(ro\.hardware\.(egl|gralloc)|vendor\.hwc\.backend_override|vendor\.minigbm\.debug|ro\.sf\.lcd_density)=' "$ANDROID_PRODUCT_OUT/vendor/build.prop"
```

The native M6 profile selects Mesa, `minigbm_msm`, the `client` backend, linear scanout buffers (`nocompression`) and 280 logical dpi. An enabled `.v500-half-client` marker in the device checkout selects a different build profile. For a graphics comparison, keep the same system, vendor and boot inputs except for the component under test.

On the selected tablet, `adb shell dumpsys SurfaceFlinger --comp-displays` reports the framebuffer dimensions and the validated composition type of each visible layer. Check these in the scene under test. To time a transition inside the shared setup window, match the target page's draw token to its presented display frame. [Android FrameTimeline](https://perfetto.dev/docs/data-sources/frametimeline)

## Temporary Trebuchet backport

The Trebuchet entry in `roomservice.xml` replaces `packages/apps/Trebuchet`. The fork is based on LineageOS 21 at `08002b5483685be3457908456afb42277eed4e08` and backports the [upstream unlock callback fix](https://github.com/LineageOS/android_packages_apps_Trebuchet/commit/a9355d4dba3f0bf93cb1a28eb738c6c05dc43ca9). A destroyed Quickstep service could otherwise register the recents input consumer a second time when its user unlocks.

When the platform includes the same fix, retire the Trebuchet override and verify first-time setup and HOME on reboot.
