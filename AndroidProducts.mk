# SPDX-License-Identifier: Apache-2.0
ifneq ($(wildcard vendor/lineage/config/common_full_phone.mk),)
PRODUCT_MAKEFILES := $(LOCAL_DIR)/lineage_cetus.mk
COMMON_LUNCH_CHOICES += lineage_cetus-trunk_staging-userdebug
endif

# OrangeFox's Android 12.1 platform uses the historical lunch product name.
ifneq ($(wildcard bootable/recovery/orangefox.mk),)
ifneq ($(wildcard vendor/recovery/OrangeFox_A12.sh),)
ifneq ($(wildcard vendor/twrp/config/common.mk),)
PRODUCT_MAKEFILES += $(LOCAL_DIR)/twrp_cetus.mk
COMMON_LUNCH_CHOICES += twrp_cetus-eng
endif
endif
endif
