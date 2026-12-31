#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
    printf 'Usage: bash tools/sync_orangefox.sh SOURCE_DIR [JOBS]\n' >&2
    exit 2
fi
repo_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
device_dir="$repo_dir/device/huawei/cetus"
if [ -d "$repo_dir/recovery/root" ]; then
    device_dir="$repo_dir"
fi
source_dir=$(realpath -m "$1")
jobs=4
if [ "$#" -eq 2 ]; then jobs=$2; fi
if [ -f "$source_dir/.repo/local_manifests/cetus-twrp.xml" ] ||
   { [ -e "$source_dir/bootable/recovery/Android.mk" ] && [ ! -f "$source_dir/bootable/recovery/orangefox.mk" ]; }; then
    printf 'Refusing to replace another recovery checkout; use a dedicated OrangeFox source directory.\n' >&2
    exit 1
fi
mkdir -p "$source_dir/.repo/local_manifests"
cd "$source_dir"
repo init -u https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp.git \
    -b twrp-12.1 --depth=1 --no-clone-bundle
manifest_file="$repo_dir/tools/manifests/cetus-orangefox.xml"
if [ -f "$manifest_file" ]; then
    cp -- "$manifest_file" .repo/local_manifests/cetus-orangefox.xml
else
cat > .repo/local_manifests/cetus-orangefox.xml <<'MANIFEST'
<?xml version="1.0" encoding="UTF-8"?>
<manifest>
  <remote name="cetus-orangefox" fetch="https://gitlab.com/" />
  <remove-project path="bootable/recovery" />
  <project name="OrangeFox/bootable/Recovery" path="bootable/recovery"
           remote="cetus-orangefox" revision="a120c3f76faa1f436acb52aa51467e7dfba0a236" />
  <project name="OrangeFox/vendor/recovery" path="vendor/recovery"
           remote="cetus-orangefox" revision="7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe" />
  <!-- Keep the tested Android 12.1 platform support alongside the R12.1 core. -->
  <extend-project name="android_system_core" path="system/core"
                  revision="ac4f36c7eb076ea2c582061a21dfc49eaa71e623" />
  <extend-project name="android_system_vold" path="system/vold"
                  revision="a164ba05c5fef288059774a776b2e6e1119957cf" />
  <extend-project name="platform/external/f2fs-tools" path="external/f2fs-tools"
                  revision="2a83ad1ac78b987352ddbabd0d5f944114910638" />
  <extend-project name="android_build" path="build/make"
                  revision="1b692e2248609f50a27c48cce53b7445cecdcfc5" />
  <extend-project name="android_vendor_twrp" path="vendor/twrp"
                  revision="664ac3aa7a569d28d902734c741a629a59bab32d" />
</manifest>
MANIFEST
fi
repo sync -c -j"$jobs" --no-clone-bundle --no-tags --fail-fast
# Apply the APEX fix to the pinned core and accept its already-applied state.
recovery_source="$source_dir/bootable/recovery"
apex_patch="$repo_dir/tools/patches/orangefox-recovery-apex.patch"
if git -C "$recovery_source" apply --check "$apex_patch" >/dev/null 2>&1; then
    git -C "$recovery_source" apply "$apex_patch"
elif ! git -C "$recovery_source" apply --check --reverse "$apex_patch" >/dev/null 2>&1; then
    printf 'OrangeFox APEX fix does not match the pinned sources or its applied state\n' >&2
    exit 1
fi
# Keep FIFO responses ordered after the complete GUI action batch.
cli_patch="$repo_dir/tools/patches/orangefox-recovery-cli.patch"
if git -C "$recovery_source" apply --check "$cli_patch" >/dev/null 2>&1; then
    git -C "$recovery_source" apply "$cli_patch"
elif ! git -C "$recovery_source" apply --check --reverse "$cli_patch" >/dev/null 2>&1; then
    printf 'OrangeFox CLI completion does not match the sources or applied state\n' >&2
    exit 1
fi
# Apply the Huawei on-disk profile before formatting or checking data images.
f2fs_source="$source_dir/external/f2fs-tools"
f2fs_patch="$repo_dir/tools/patches/orangefox-f2fs-tools.patch"
if git -C "$f2fs_source" apply --check "$f2fs_patch" >/dev/null 2>&1; then
    git -C "$f2fs_source" apply "$f2fs_patch"
elif ! git -C "$f2fs_source" apply --check --reverse "$f2fs_patch" >/dev/null 2>&1; then
    printf 'Huawei F2FS compatibility does not match the Recovery sources or its applied state\n' >&2
    exit 1
fi
# Track rebuilt utilities when staging the recovery ramdisk.
relink_patch="$repo_dir/tools/patches/orangefox-recovery-relink.patch"
if git -C "$recovery_source" apply --check "$relink_patch" >/dev/null 2>&1; then
    git -C "$recovery_source" apply "$relink_patch"
elif ! git -C "$recovery_source" apply --check --reverse "$relink_patch" >/dev/null 2>&1; then
    printf 'OrangeFox utility relink dependencies do not match the sources or applied state\n' >&2
    exit 1
fi
# Fetch the exact theme gitlink recorded by the pinned recovery core.
git -C "$source_dir/bootable/recovery" \
    -c submodule.gui/theme.url=https://gitlab.com/OrangeFox/misc/theme.git \
    submodule update --init --depth=1 gui/theme
repo manifest -r -o .repo/mate50-orangefox-pinned.xml
# Verify the pinned community release and its historical FOX_VERSION mechanism.
python3 "$repo_dir/tools/check_orangefox_release.py" "$source_dir" \
    --release-config "$device_dir/recovery/orangefox-release.json" \
    --device-config "$device_dir/recovery/orangefox.mk"
printf 'OrangeFox R12.1 release check passed\n'
