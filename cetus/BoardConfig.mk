# SPDX-License-Identifier: Apache-2.0
DEVICE_PATH := device/huawei/cetus

TARGET_BOARD_PLATFORM := taro
TARGET_BOOTLOADER_BOARD_NAME := taro
TARGET_NO_BOOTLOADER := true

ifeq ($(TARGET_PRODUCT),twrp_cetus)
include $(DEVICE_PATH)/recovery/BoardConfig.mk
else
# The factory Android 12 vendor supplies the device HALs and kernel modules.
include build/make/target/board/generic_arm64/BoardConfig.mk

BOARD_SYSTEMIMAGE_PARTITION_SIZE := 3686793216
BOARD_SYSTEMIMAGE_PARTITION_RESERVED_SIZE :=
BOARD_SUPER_PARTITION_SIZE := 7776239616
BOARD_GSI_DYNAMIC_PARTITIONS_SIZE := 3686793216

BOARD_SEPOLICY_M4DEFS += target_huawei_cetus=true
SYSTEM_EXT_PRIVATE_SEPOLICY_DIRS += $(DEVICE_PATH)/sepolicy/private

TARGET_SYSTEM_PROP += $(DEVICE_PATH)/system.prop
endif
