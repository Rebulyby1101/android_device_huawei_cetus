#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

if [ "$#" -gt 1 ]; then
    printf 'Usage: bash device/huawei/cetus/recovery/apply-input-display-patch.sh [SOURCE_DIR]\n' >&2
    exit 2
fi
recovery_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
source_dir=$(cd -- "${1:-$recovery_dir/../../../..}" && pwd)
recovery_source="$source_dir/bootable/recovery"
patch_file="$recovery_dir/patches/input-display.patch"
if [ ! -f "$recovery_source/minuitwrp/events.cpp" ] || [ ! -f "$patch_file" ]; then
    printf 'Missing recovery sources or patch for %s\n' "$source_dir" >&2
    exit 1
fi

files=(
    minuitwrp/events.cpp
    minuitwrp/graphics.cpp
    minuitwrp/graphics_drm.cpp
    minuitwrp/tests/events_protocol_a_test.py
    minuitwrp/tests/graphics_blank_test.py
)
for file in "${files[@]}"; do
    if git -C "$recovery_source" apply --check --include="$file" "$patch_file" 2>/dev/null; then
        git -C "$recovery_source" apply --include="$file" "$patch_file"
        printf 'Applied %s\n' "$file"
    elif git -C "$recovery_source" apply --reverse --check --include="$file" "$patch_file" 2>/dev/null; then
        printf 'Already applied %s\n' "$file"
    else
        printf 'Cannot apply or verify %s in %s\n' "$file" "$recovery_source" >&2
        exit 1
    fi
done
