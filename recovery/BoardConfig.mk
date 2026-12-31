# SPDX-License-Identifier: Apache-2.0
TARGET_ARCH := arm64
TARGET_ARCH_VARIANT := armv8-a
TARGET_CPU_VARIANT := generic
TARGET_CPU_ABI := arm64-v8a

TARGET_NO_KERNEL := true
BOARD_EXCLUDE_KERNEL_FROM_RECOVERY_IMAGE := true
BOARD_BOOT_HEADER_VERSION := 4
BOARD_MKBOOTIMG_ARGS += --header_version 4
BOARD_KERNEL_PAGESIZE := 4096
BOARD_RECOVERYIMAGE_PARTITION_SIZE := 41943040
BOARD_FLASH_BLOCK_SIZE := 262144
BOARD_AVB_ENABLE := false

TARGET_USERIMAGES_USE_EXT4 := true
TARGET_USERIMAGES_USE_F2FS := true
BOARD_HAS_LARGE_FILESYSTEM := true
RECOVERY_SDCARD_ON_DATA := true
BOARD_USES_METADATA_PARTITION := true
TARGET_COPY_OUT_VENDOR := vendor
BOARD_SUPER_PARTITION_SIZE := 7776239616

TARGET_RECOVERY_DEVICE_DIRS := $(DEVICE_PATH)
TW_EXCLUDE_DEFAULT_USB_INIT := true
TARGET_RECOVERY_FSTAB := $(DEVICE_PATH)/recovery/twrp.fstab
TARGET_RECOVERY_PIXEL_FORMAT := RGBX_8888
TARGET_USES_MKE2FS := true
TARGET_USES_LOGD := true
TW_USE_LEGACY_BATTERY_SERVICES := true
TWRP_INCLUDE_LOGCAT := true
TARGET_SCREEN_DENSITY := 520

TW_THEME := portrait_hdpi
TW_EXTRA_LANGUAGES := true
TW_DEFAULT_LANGUAGE := zh_CN
TW_BRIGHTNESS_PATH := /sys/class/backlight/panel0-backlight/brightness
TW_MAX_BRIGHTNESS := 4095
TW_DEFAULT_BRIGHTNESS := 2048
TW_CUSTOM_CPU_TEMP_PATH := "/sys/class/thermal/thermal_zone27/temp"
TW_INCLUDE_FASTBOOTD := true
TW_INCLUDE_RESETPROP := true
# cetus-module-load is the single ordered loader for captured vendor_boot modules.

# Match the factory Keymaster blob version properties during FBE bring-up.
PLATFORM_SECURITY_PATCH := 2022-08-01
VENDOR_SECURITY_PATCH := 2018-06-19
TW_INCLUDE_CRYPTO := true
TW_INCLUDE_CRYPTO_FBE := true

ifeq ($(wildcard bootable/recovery/orangefox.mk),)
$(error Cetus recovery requires the OrangeFox R12.1 core)
endif
ifeq ($(wildcard vendor/recovery/OrangeFox_A12.sh),)
$(error Cetus recovery requires the OrangeFox Android 12 vendor)
endif
ifneq ($(strip $(NOT_ORANGEFOX)),)
$(error NOT_ORANGEFOX is incompatible with the Cetus recovery target)
endif
include $(DEVICE_PATH)/recovery/orangefox.mk
