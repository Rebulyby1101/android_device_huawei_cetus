# Huawei Mate 50 device tree

This repository contains the LineageOS 24 device configuration for the Huawei Mate 50 CET-AL00 (`cetus`, Qualcomm `taro` / SM8475).

## Current status

Bring-up is experimental. The device currently uses its factory Android 12 vendor implementation (API 31). The LineageOS 24 system build is still in progress, and a LineageOS system image has not yet been validated on the phone. Recovery configuration and diagnostic scripts are included, with recovery-image validation tracked separately from the system build.

## Repository contents

- `AndroidProducts.mk`, `BoardConfig.mk`, `device.mk`, and `lineage_cetus.mk` define the device and product configuration.
- `apply-patches.sh` and `patches/lineage24/` carry the platform compatibility and build changes used for this device.
- `overlay/` contains device-specific framework resource overlays.
- `proprietary-files.txt` lists the factory files used to generate the matching vendor repository.
- `recovery/` and `twrp_cetus.mk` contain device-specific recovery configuration and init scripts.
- `sepolicy/` and `system.prop` contain device policy and system properties.

The matching proprietary files are maintained separately in the private `android_vendor_huawei_cetus` repository. Kernel build metadata and scripts are maintained separately in `android_kernel_huawei_cetus`. That repository stages the matching Huawei kernel source archive and supports plain and BakaSU builds. The product `systemimage` build does not compile or validate those kernels.

## Build

Initialize a LineageOS 24 source tree and add the private Mate 50 manifest before syncing. GitHub authentication is required to fetch the private repositories.

```bash
repo init -u https://github.com/LineageOS/android.git -b lineage-24.0
mkdir -p .repo/local_manifests
git clone --depth=1 --branch=lineage-24.0 \
  https://github.com/Lazyberry125/mate50-lineageos24-manifest.git \
  /tmp/mate50-lineageos24-manifest
cp /tmp/mate50-lineageos24-manifest/mate50.xml \
  .repo/local_manifests/mate50.xml
repo sync
bash device/huawei/cetus/apply-patches.sh
source build/envsetup.sh
breakfast cetus userdebug
m systemimage
```

The patch helper verifies each platform project before applying its patch and accepts patches that are already applied. Run it after syncing the source.

The current product targets a system image using the factory vendor stack. Successful compilation, installation, and device boot are separate validation steps.

## Device

| Property | Value |
| --- | --- |
| Model | Huawei Mate 50 CET-AL00 |
| Device codename | `cetus` |
| Platform | Qualcomm `taro` / SM8475 |
| Vendor base | Android 12 / API 31 |
| LineageOS branch | `lineage-24.0` |
