#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

if [ "$#" -gt 1 ]; then
    printf 'Usage: bash device/huawei/cetus/apply-patches.sh [SOURCE_DIR]\n' >&2
    exit 2
fi
device_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
source_dir=$(realpath "${1:-$device_dir/../../..}")
[ -f "$source_dir/build/envsetup.sh" ]
[ -f "$source_dir/vendor/lineage/vars/aosp_target_release" ]

for project in build/blueprint build/soong build/make frameworks/base system/core system/sepolicy system/linkerconfig external/f2fs-tools; do
    patch_file="$device_dir/patches/lineage24/${project//\//-}.patch"
    if git -C "$source_dir/$project" apply --check "$patch_file" 2>/dev/null; then
        git -C "$source_dir/$project" apply "$patch_file"
    elif ! git -C "$source_dir/$project" apply --reverse --check "$patch_file" 2>/dev/null; then
        printf 'Cannot apply or verify %s in %s\n' "$patch_file" "$source_dir/$project" >&2
        exit 1
    fi
done
