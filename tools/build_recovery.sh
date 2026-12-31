#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -eo pipefail

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
    printf 'Usage: bash tools/build_recovery.sh SOURCE_DIR [JOBS]\n' >&2
    exit 2
fi
repo_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
device_dir="$repo_dir/device/huawei/cetus"
if [ -d "$repo_dir/recovery/root" ]; then
    device_dir="$repo_dir"
fi
source_dir=$(realpath "$1")
jobs=${2:-1}
[ -f "$source_dir/build/envsetup.sh" ]
[ -f "$source_dir/vendor/twrp/config/common.mk" ]
# The Android 12.1 platform and lunch name are shared; the recovery is not.
if [ ! -f "$source_dir/bootable/recovery/orangefox.mk" ] ||
   [ ! -f "$source_dir/vendor/recovery/OrangeFox_A12.sh" ]; then
    printf 'Cetus requires OrangeFox R12.1 core and vendor; refusing to modify this checkout.\n' >&2
    exit 1
fi
unset NOT_ORANGEFOX
python3 "$repo_dir/tools/check_orangefox_release.py" "$source_dir" \
    --release-config "$device_dir/recovery/orangefox-release.json" \
    --device-config "$device_dir/recovery/orangefox.mk"
# The historical core pins its theme as a Git submodule.
git -C "$source_dir/bootable/recovery" \
    -c submodule.gui/theme.url=https://gitlab.com/OrangeFox/misc/theme.git \
    submodule update --init --depth=1 gui/theme
target_device_dir="$source_dir/device/huawei/cetus"
mkdir -p "$target_device_dir"
if [ ! "$device_dir" -ef "$target_device_dir" ]; then
    rsync -a --delete --exclude=.git "$device_dir/" "$target_device_dir/"
fi
# Apply device-scoped init, ramdisk, policy, and recovery utility fixes.
for core_patch in "$repo_dir/tools/patches/twrp-system-core-init.patch" \
                  "$repo_dir/tools/patches/twrp-system-core-policy.patch" \
                  "$repo_dir/tools/patches/twrp-system-core-recovery-runtime.patch" \
                  "$repo_dir/tools/patches/twrp-system-core-dmctl.patch"; do
    if patch --batch --forward --dry-run -d "$source_dir/system/core" -p1 < "$core_patch" >/dev/null 2>&1; then
        patch --batch --forward -d "$source_dir/system/core" -p1 < "$core_patch"
    elif ! patch --batch --reverse --dry-run -d "$source_dir/system/core" -p1 < "$core_patch" >/dev/null 2>&1; then
        printf 'Android 12.1 system/core sources do not match the Cetus patch or its applied state: %s\n' "$core_patch" >&2
        exit 1
    fi
done
# Cetus enters recovery before procfs exists, so its entry point must be static.
make_patch="$repo_dir/tools/patches/twrp-build-make-init.patch"
if patch --batch --forward --dry-run -d "$source_dir/build/make" -p1 < "$make_patch" >/dev/null 2>&1; then
    patch --batch --forward -d "$source_dir/build/make" -p1 < "$make_patch"
elif ! patch --batch --reverse --dry-run -d "$source_dir/build/make" -p1 < "$make_patch" >/dev/null 2>&1; then
    printf 'OrangeFox recovery init rule does not match the Cetus patch or its applied state\n' >&2
    exit 1
fi
# Keep recovery usable when encrypted or unavailable storage has no partition match.
# Apply per file so storage-only checkouts also receive the input parser fixes.
recovery_patch="$repo_dir/tools/patches/orangefox-recovery-storage.patch"
recovery_source="$source_dir/bootable/recovery"
recovery_patch_files=$(git -C "$recovery_source" apply --numstat "$recovery_patch")
while IFS=$'\t' read -r added removed recovery_file; do
    if git -C "$recovery_source" apply --check --include="$recovery_file" "$recovery_patch" >/dev/null 2>&1; then
        git -C "$recovery_source" apply --include="$recovery_file" "$recovery_patch"
    elif ! git -C "$recovery_source" apply --check --reverse --include="$recovery_file" "$recovery_patch" >/dev/null 2>&1; then
        printf 'Recovery source does not match the Cetus patch or its applied state: %s\n' "$recovery_file" >&2
        exit 1
    fi
done <<< "$recovery_patch_files"
# Apply the APEX fix for existing source trees that bypass sync.
apex_patch="$repo_dir/tools/patches/orangefox-recovery-apex.patch"
if git -C "$recovery_source" apply --check "$apex_patch" >/dev/null 2>&1; then
    git -C "$recovery_source" apply "$apex_patch"
elif ! git -C "$recovery_source" apply --check --reverse "$apex_patch" >/dev/null 2>&1; then
    printf 'Recovery APEX fix does not match the pinned sources or its applied state\n' >&2
    exit 1
fi
# Match the factory kernel's checkpoint, bitmap and journal layout.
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
    printf 'Recovery utility relink dependencies do not match the sources or applied state\n' >&2
    exit 1
fi
# Cetus stock FBE is pending; keep recovery startup bounded and /data locked.
vold_patch="$repo_dir/tools/patches/orangefox-vold-keystore-timeout.patch"
if git -C "$source_dir/system/vold" apply --check "$vold_patch" >/dev/null 2>&1; then
    git -C "$source_dir/system/vold" apply "$vold_patch"
elif ! git -C "$source_dir/system/vold" apply --check --reverse "$vold_patch" >/dev/null 2>&1; then
    printf 'Recovery vold FBE guard does not match the pinned sources or its applied state\n' >&2
    exit 1
fi
fbe_patch="$repo_dir/tools/patches/orangefox-recovery-fbe-timeout.patch"
if git -C "$recovery_source" apply --check "$fbe_patch" >/dev/null 2>&1; then
    git -C "$recovery_source" apply "$fbe_patch"
elif ! git -C "$recovery_source" apply --check --reverse "$fbe_patch" >/dev/null 2>&1; then
    printf 'Recovery FBE state guard does not match the pinned sources or its applied state\n' >&2
    exit 1
fi
battery_patch="$repo_dir/tools/patches/orangefox-recovery-battery.patch"
if git -C "$recovery_source" apply --check "$battery_patch" >/dev/null 2>&1; then
    git -C "$recovery_source" apply "$battery_patch"
elif ! git -C "$recovery_source" apply --check --reverse "$battery_patch" >/dev/null 2>&1; then
    printf 'OrangeFox battery gauges do not match the pinned sources or applied state\n' >&2
    exit 1
fi
brightness_patch="$repo_dir/tools/patches/orangefox-recovery-brightness.patch"
if git -C "$recovery_source" apply --check "$brightness_patch" >/dev/null 2>&1; then
    git -C "$recovery_source" apply "$brightness_patch"
elif ! git -C "$recovery_source" apply --check --reverse "$brightness_patch" >/dev/null 2>&1; then
    printf 'OrangeFox brightness bounds do not match the pinned sources or applied state\n' >&2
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
build_patch="$repo_dir/tools/patches/orangefox-recovery-build.patch"
if git -C "$recovery_source" apply --check "$build_patch" >/dev/null 2>&1; then
    git -C "$recovery_source" apply "$build_patch"
elif ! git -C "$recovery_source" apply --check --reverse "$build_patch" >/dev/null 2>&1; then
    printf 'OrangeFox Soong compatibility does not match the pinned sources\n' >&2
    exit 1
fi
split_patch="$repo_dir/tools/patches/orangefox-recovery-split.patch"
if patch --batch --forward --dry-run -d "$source_dir/bootable/recovery" -p1 < "$split_patch" >/dev/null 2>&1; then
    patch --batch --forward -d "$source_dir/bootable/recovery" -p1 < "$split_patch"
elif ! patch --batch --reverse --dry-run -d "$source_dir/bootable/recovery" -p1 < "$split_patch" >/dev/null 2>&1; then
    printf 'OrangeFox split recovery sources do not match the Cetus patch or its applied state\n' >&2
    exit 1
fi
vendor_patch="$repo_dir/tools/patches/orangefox-vendor-addons.patch"
if patch --batch --forward --dry-run -d "$source_dir/vendor/recovery" -p1 < "$vendor_patch" >/dev/null 2>&1; then
    patch --batch --forward -d "$source_dir/vendor/recovery" -p1 < "$vendor_patch"
elif ! patch --batch --reverse --dry-run -d "$source_dir/vendor/recovery" -p1 < "$vendor_patch" >/dev/null 2>&1; then
    printf 'OrangeFox addon preprocessing does not match the Cetus patch or its applied state\n' >&2
    exit 1
fi
fox_make_patch="$repo_dir/tools/patches/orangefox-build-make.patch"
if patch --batch --forward --dry-run -d "$source_dir/build/make" -p1 < "$fox_make_patch" >/dev/null 2>&1; then
    patch --batch --forward -d "$source_dir/build/make" -p1 < "$fox_make_patch"
elif ! patch --batch --reverse --dry-run -d "$source_dir/build/make" -p1 < "$fox_make_patch" >/dev/null 2>&1; then
    printf 'OrangeFox image hooks do not match the Cetus build sources\n' >&2
    exit 1
fi
# A pinned minimal checkout can verify all device patches without starting Soong.
if [ "${CETUS_RECOVERY_PREPARE_ONLY:-0}" = 1 ]; then
    printf 'Cetus OrangeFox source preparation complete; no recovery image built.\n'
    exit 0
fi
cd "$source_dir"
export LC_ALL=C
# Required by the upstream minimal TWRP manifest, which omits CTS/VTS projects.
export ALLOW_MISSING_DEPENDENCIES=true
source build/envsetup.sh
lunch twrp_cetus-eng
m recoveryimage -j"$jobs"
