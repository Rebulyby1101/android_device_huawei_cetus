# SPDX-License-Identifier: Apache-2.0
# Keep the generic system/vendor interface and package the matching VNDK 31.
$(call inherit-product, $(SRC_TARGET_DIR)/product/aosp_arm64.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/gsi_release.mk)
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)
$(call inherit-product, device/huawei/cetus/device.mk)

# This is a GSI-based device product: override gsi_release.mk so the
# retained factory API31 vendor receives the correct first API level.
PRODUCT_SHIPPING_API_LEVEL := 31

PRODUCT_NAME := lineage_cetus
PRODUCT_DEVICE := cetus
PRODUCT_BRAND := HUAWEI
PRODUCT_MANUFACTURER := HUAWEI
PRODUCT_MODEL := Huawei Mate 50

PRODUCT_SYSTEM_NAME := lineage_cetus
PRODUCT_SYSTEM_DEVICE := cetus
PRODUCT_SYSTEM_BRAND := HUAWEI
PRODUCT_SYSTEM_MANUFACTURER := HUAWEI
PRODUCT_SYSTEM_MODEL := Huawei Mate 50

PRODUCT_GMS_CLIENTID_BASE := android-huawei
