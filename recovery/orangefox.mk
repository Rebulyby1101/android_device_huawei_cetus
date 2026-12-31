# SPDX-License-Identifier: Apache-2.0
# Huawei Mate 50 (cetus), using the existing twrp_cetus product.
# Include after recovery/BoardConfig.mk for the pinned R12.1 community baseline.

FOX_VERSION := R12.1
FOX_BUILD_TYPE := Unofficial
FOX_BUILD_DEVICE := cetus

# Physical panel size. OrangeFox portrait_hdpi uses a 1080-wide coordinate space.
# Its theme height is round(2700 * 1080 / 1224).
TARGET_SCREEN_WIDTH := 1224
TARGET_SCREEN_HEIGHT := 2700
OF_SCREEN_H := 2382

# Convert the captured 122-pixel top cutout inset to 1080-wide theme units.
# Side padding matches the theme toolbar and clears the rounded panel corners.
OF_STATUS_H := 108
OF_STATUS_INDENT_LEFT := 48
OF_STATUS_INDENT_RIGHT := 48
OF_CLOCK_POS := 0
OF_HIDE_NOTCH := 0

# Disable MIUI-specific processing, OTA menus and property checks.
OF_DISABLE_MIUI_SPECIFIC_FEATURES := 1
OF_DISABLE_OTA_MENU := 1
OF_DISABLE_MIUI_OTA_BY_DEFAULT := 1
OF_NO_ADDITIONAL_MIUI_PROPS_CHECK := 1
OF_NO_MIUI_PATCH_WARNING := 1

# recovery/BoardConfig.mk supplies thermal_zone27 and panel brightness settings.
# prepare_recovery.py overlays recovery/root, including touch startup and USB init.
TW_EXCLUDE_DEFAULT_USB_INIT := true
TW_USE_LEGACY_BATTERY_SERVICES := true
OF_USE_LEGACY_BATTERY_SERVICES := 1

# Supplied by the captured PM8350C flash module in the recovery ramdisk.
OF_FL_PATH1 := /sys/class/leds/led:torch_0
OF_FL_PATH2 := /sys/class/leds/led:switch_0

# The postprocessor copies this full block-device path into RECOVERY_PARTITION.
FOX_RECOVERY_INSTALL_PARTITION := /dev/block/bootdevice/by-name/recovery_ramdisk
OF_RECOVERY_RAMDISK_PARTITION := /recovery_ramdisk

# The release artifact is recovery_ramdisk.img from prepare_recovery.py's
# Huawei legacy-LZ4/AVB packaging. Disable the generic AOSP-image installer zip.
BOARD_RAMDISK_USE_LZ4 := true
OF_USE_LZ4_COMPRESSION := 1
OF_DISABLE_UPDATEZIP := 1

# Android mksh supplies the recovery shell and the device logging scripts.
FOX_REMOVE_BASH := 1
TW_EXCLUDE_LPDUMP := true

# Exclude the bundled root and init.d installers from the addon menu/package.
FOX_DELETE_MAGISK_ADDON := 1
FOX_DELETE_INITD_ADDON := 1

# Android 12 config.mk rejects global Make export directives. Expand this block
# in the postprocessing recipe and use the same exports in /tmp/cetus/fox_env.sh,
# which vendor/recovery/OrangeFox_A12.sh sources before reading its options.
define CETUS_ORANGEFOX_POSTPROCESS_EXPORTS
export FOX_VERSION="$(FOX_VERSION)"; \
export FOX_BUILD_TYPE="$(FOX_BUILD_TYPE)"; \
export FOX_BUILD_DEVICE="$(FOX_BUILD_DEVICE)"; \
export TARGET_SCREEN_WIDTH="$(TARGET_SCREEN_WIDTH)"; \
export TARGET_SCREEN_HEIGHT="$(TARGET_SCREEN_HEIGHT)"; \
export OF_SCREEN_H="$(OF_SCREEN_H)"; \
export OF_DISABLE_MIUI_SPECIFIC_FEATURES="$(OF_DISABLE_MIUI_SPECIFIC_FEATURES)"; \
export OF_DISABLE_OTA_MENU="$(OF_DISABLE_OTA_MENU)"; \
export OF_DISABLE_MIUI_OTA_BY_DEFAULT="$(OF_DISABLE_MIUI_OTA_BY_DEFAULT)"; \
export OF_NO_ADDITIONAL_MIUI_PROPS_CHECK="$(OF_NO_ADDITIONAL_MIUI_PROPS_CHECK)"; \
export OF_NO_MIUI_PATCH_WARNING="$(OF_NO_MIUI_PATCH_WARNING)"; \
export TW_EXCLUDE_DEFAULT_USB_INIT="$(TW_EXCLUDE_DEFAULT_USB_INIT)"; \
export TW_USE_LEGACY_BATTERY_SERVICES="$(TW_USE_LEGACY_BATTERY_SERVICES)"; \
export OF_USE_LEGACY_BATTERY_SERVICES="$(OF_USE_LEGACY_BATTERY_SERVICES)"; \
export FOX_RECOVERY_INSTALL_PARTITION="$(FOX_RECOVERY_INSTALL_PARTITION)"; \
export BOARD_RAMDISK_USE_LZ4="$(BOARD_RAMDISK_USE_LZ4)"; \
export OF_USE_LZ4_COMPRESSION="$(OF_USE_LZ4_COMPRESSION)"; \
export OF_DISABLE_UPDATEZIP="$(OF_DISABLE_UPDATEZIP)"; \
export FOX_REMOVE_BASH="$(FOX_REMOVE_BASH)"; \
export FOX_DELETE_MAGISK_ADDON="$(FOX_DELETE_MAGISK_ADDON)"; \
export FOX_DELETE_INITD_ADDON="$(FOX_DELETE_INITD_ADDON)";
endef
