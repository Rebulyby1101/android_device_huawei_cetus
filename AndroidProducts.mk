# SPDX-License-Identifier: Apache-2.0
ifneq ($(wildcard vendor/lineage/config/common_full_phone.mk),)
PRODUCT_MAKEFILES := $(LOCAL_DIR)/lineage_cetus.mk
COMMON_LUNCH_CHOICES += lineage_cetus-trunk_staging-userdebug
endif

ifneq ($(wildcard vendor/twrp/config/common.mk),)
PRODUCT_MAKEFILES += $(LOCAL_DIR)/twrp_cetus.mk
COMMON_LUNCH_CHOICES += twrp_cetus-eng
endif
