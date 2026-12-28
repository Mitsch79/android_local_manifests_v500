# LineageOS 21 for the LG G Pad 8.3 Wi-Fi (V500)

Use a regular LineageOS 21 checkout and one local manifest. The physical tablet target is `lineage_v500_product-ap2a-userdebug`. It builds Android 14 for ARMv7, Linux 6.1.177, the V500 firmware and the Adreno 320 graphics stack. This development target still uses permissive SELinux.

Find the [V500 repositories on GitHub](https://github.com/search?q=user%3AMitsch79+topic%3Alg-v500+fork%3Atrue&type=repositories) by the topics `v500`, `lg-v500` and `lineageos-21`. The Mitsch79 forks keep the platform repository names so their paths and upstream comparisons stay stable. The regular manifest selects the `lineage-21.0` branches.

## Build from a clean checkout

Use the usual Linux LineageOS 21 build prerequisites. On Ubuntu 22.04 the additional graphics build packages are `meson`, `ninja-build` and `python3-mako`. Install these once on the build host. Meson 0.61.2 and Ninja 1.10.1 were used for the V500 build. Keep the sources on a case-sensitive filesystem.

From an empty directory, initialize LineageOS. Skip this first command in an existing LineageOS 21 checkout.

```sh
repo init -u https://github.com/LineageOS/android.git -b lineage-21.0 --git-lfs
```

Add the local manifest, sync and build.

```sh
mkdir -p .repo/local_manifests
curl -fL https://raw.githubusercontent.com/Mitsch79/android_local_manifests_v500/lineage-21.0/roomservice.xml -o .repo/local_manifests/roomservice.xml
repo sync -c
source build/envsetup.sh
lunch lineage_v500_product-ap2a-userdebug
m
```

The main outputs are `boot.img` and `system.img` in `$ANDROID_PRODUCT_OUT`. To build only this pair use `m bootimage systemimage`. This target keeps the existing recovery separate. A successful build alone does not establish that an update package is safe to install.

## What the manifest provides

- [Kernel](https://github.com/Mitsch79/android_kernel_lge_v500/tree/lineage-21.0) at `kernel/lge/v500` with the full source, `v500_defconfig` and all 43 firmware and calibration inputs.
- [Device](https://github.com/Mitsch79/android_device_lge_v500/tree/lineage-21.0) at `device/lge/v500` with product configuration, Android HALs, boot logo and the LG boot image packaging hook.
- [Vendor](https://github.com/Mitsch79/android_vendor_lge_v500/tree/lineage-21.0) at `vendor/lge/v500` with the complete Mesa 23.2.1 build sources and the V500 Freedreno changes already integrated.
- [Native framework](https://github.com/Mitsch79/android_frameworks_native/tree/lineage-21.0) at `frameworks/native` preserves 64-bit display statistics on ARM32. The platform projects keep their upstream Git ancestry.
- [Media framework](https://github.com/Mitsch79/android_frameworks_av/tree/lineage-21.0) at `frameworks/av` follows the reviewed LineageOS 21 source. The WebView crop diagnostics stay on a separate development branch.
- The existing LineageOS 21 overrides for charging, recovery display, media, hardware services and low-memory UI performance. Each V500 repository appears once on `lineage-21.0`.

The build uses the synced source files directly. There is no separate kernel preparation step, firmware download, graphics source download or per-user makefile. Generated shader caches are optional.

## Merging LineageOS and security updates

The regular manifest selects fourteen V500 projects. The standard build keeps the AOSP composer selected by the stock Android manifest.

Run the following commands in this manifest repository. The first command previews missing LineageOS commits using the authenticated GitHub CLI. The second runs offline regression tests. After synchronizing a V500 Android checkout, add `--android-top /path/to/android` to check its effective manifest and SurfaceFlinger source.

```sh
python3 -B release/check-github.py
python3 -B release/test-v500.py
```

For a release, [compare the exact upstream revisions](release/upstream.md), including the AOSP projects. Merge changes in each affected repository, rerun the tests, build and test the device. CI runs the repository checks on pushes and pull requests targeting `lineage-21.0`. Keep full history for integration work. The build consumes the checked-out files directly.

## Optional H92 composer experiment

**Use a separate test checkout.** The [H92 override](experimental/roomservice-h92.xml) replaces only `external/drm_hwcomposer`. It does not provide the matching MDP4 and rotator kernel interfaces, buffer producer changes or codec integration. The regular V500 checkout alone lacks these dependencies. Keep this experiment out of release builds.

The override tracks the [experimental composer branch](https://github.com/Mitsch79/android_external_drm_hwcomposer/tree/lineage-21.0). The reviewed H92 source was [2d15052e](https://github.com/Mitsch79/android_external_drm_hwcomposer/commit/2d15052e3dfd3bcd2e6014b4a5c0b03db2164270). Record the actual revision after each sync.

To opt in, first add the regular `roomservice.xml` as described above. In the test checkout only, save the additional file as `v500-h92.xml` so Repo reads it after `roomservice.xml`. Neither the regular manifest nor the older pinned entry point includes it automatically.

```sh
curl -fL https://raw.githubusercontent.com/Mitsch79/android_local_manifests_v500/lineage-21.0/experimental/roomservice-h92.xml -o .repo/local_manifests/v500-h92.xml
repo sync -c
git -C external/drm_hwcomposer rev-parse HEAD
```

In the manifest repository, run `python3 -B release/test-v500.py --include-hwc --android-top "$V500_TEST_TOP"` with the test checkout root in `V500_TEST_TOP`. This checks the combined fifteen-project selection and runs the native and composer host tests. It cannot verify the hardware dependencies on the tablet.

## Moving from the earlier build layout

Use a fresh checkout for the simplest migration. Keep a backup of any local work. Older checkouts may have a generated kernel under `kernel/lge/v500`, a generated `external/mesa3d-v500`, a device-local `mesa23.mk` and extra V500 XML files. Keep those generated trees and old overrides outside the new checkout to avoid path conflicts. For a standard checkout, [roomservice.xml](roomservice.xml) is the only V500 manifest required.

The [optional manifest check](release/check-roomservice.py) and [older pinned platform entry point](release/pinned.xml) remain available for reproducing the platform baseline. To record the exact revisions used by any checkout, run `repo manifest -r -o source-manifest.xml`.

[Kernel comparison](Kernelvergleich.md) · [Device milestones](Meilensteine.md) · [Migration notes](Migrationsleitfaden/Portierung.md)
