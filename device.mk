# SPDX-License-Identifier: Apache-2.0
# Huawei Cetus, CET-AL00, factory 4.0.0.128(C00E116).
PRODUCT_SHIPPING_API_LEVEL := 31
PRODUCT_TARGET_VNDK_VERSION := 31
PRODUCT_EXTRA_VNDK_VERSIONS := 31
MODULE_BUILD_FROM_SOURCE := true

# Limit analysis of standalone test suites in the device image build.
PRODUCT_SOURCE_ROOT_DIRS += \
    -cts/hostsidetests/ \
    -cts/tests/ \
    -platform_testing/tests/ \
    -development/samples/ \
    -packages/services/display_safety/ \
    -test/cts-root/ \
    cts/hostsidetests/appcompat/host/lib/Android.bp \
    cts/hostsidetests/appsecurity/Android.bp \
    cts/hostsidetests/appsecurity/certs/ \
    cts/hostsidetests/appsecurity/test-apps/AccessSerialLegacy/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/AccessSerialModern/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/AppAccessData/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/AppDataIsolationTestApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/AppWithData/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/ApplicationVisibilityCrossUserApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/CorruptApkTests/ \
    cts/hostsidetests/appsecurity/test-apps/DeclareNotRuntimePermissions/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/DeclarePermissionsWithSpacesApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/DeviceIdentifiers/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/DuplicatePermissionDeclareApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/DuplicatePermissionSameGroup/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/EncryptionApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/EphemeralTestApp/ \
    cts/hostsidetests/appsecurity/test-apps/EscalateToRuntimePermissions/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/ExternalStorageApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/InstantCookieApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/InstantCookieApp2/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/InstantUpgradeApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/InstrumentationAppDiffCert/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/IsolatedSplitApp/ \
    cts/hostsidetests/appsecurity/test-apps/KeyRotationTest/ \
    cts/hostsidetests/appsecurity/test-apps/KeyStoreManagerTest/ \
    cts/hostsidetests/appsecurity/test-apps/ListeningPortsApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/LocationPolicyApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/MajorVersionApp/ \
    cts/hostsidetests/appsecurity/test-apps/MalformedDuplicatePermission/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/MediaStorageApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/MultiUserStorageApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/NoDataStorageApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/NoRestartApp/ \
    cts/hostsidetests/appsecurity/test-apps/OrderedActivityApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/PackageAccessApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/PackageInstallerPermissionRequestApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/PackageInstallerWhitelistApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/PermissionDeclareApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/PermissionDeclareAppCompat/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/PrivilegedUpdateApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/ReadExternalStorageApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/ReadSettingsFieldsApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/RoleSecurityTestApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/SessionInspector/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/SettingsProviderInvalidKeyTestApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/SharedUidInstall/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/SharedUidInstallDiffCert/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/SimpleAppInstall/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/SimpleAppInstallDiffCert/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/SplitApp/ \
    cts/hostsidetests/appsecurity/test-apps/StatsdSecurityApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/StorageApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/StorageStatsApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/TargetInstrumentationApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/UseEmbeddedDexApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/UsePermissionDiffCert/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/UseProcessFailActivity/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/UseProcessFailApplication/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/UseProcessFailProvider/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/UseProcessFailReceiver/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/UseProcessFailService/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/UseProcessSuccess/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/V32HybridSigningScheme/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/V3SigningSchemeRotation/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/WriteExternalStorageApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/WriteExternalStorageApp2/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/malBadKey/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/malNoDef/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/malOneDef/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/permDef/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/permUse/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/testApp/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/uA/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/uAuB/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/uB/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/uBsharedUser/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/uEcA/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/keysets/uNone/Android.bp \
    cts/hostsidetests/appsecurity/test-apps/rro/ \
    cts/hostsidetests/appsecurity/test-apps/tinyapp/Android.bp \
    cts/hostsidetests/backup/ \
    cts/hostsidetests/car/util/Android.bp \
    cts/hostsidetests/compilation/ \
    cts/hostsidetests/devicepolicy/app/SuspensionChecker/Android.bp \
    cts/hostsidetests/devicepolicy/app/TestIme/Android.bp \
    cts/hostsidetests/inputmethodservice/common/Android.bp \
    cts/hostsidetests/inputmethodservice/deviceside/ime1/Android.bp \
    cts/hostsidetests/inputmethodservice/deviceside/lib/Android.bp \
    cts/hostsidetests/os/test-apps/StaticSharedLibConsumerApp1/Android.bp \
    cts/hostsidetests/os/test-apps/StaticSharedLibConsumerApp3/Android.bp \
    cts/hostsidetests/os/test-apps/StaticSharedLibProviderApp1/Android.bp \
    cts/hostsidetests/os/test-apps/StaticSharedLibProviderApp7/Android.bp \
    cts/hostsidetests/os/test-apps/StaticSharedLibProviderAppRecursive/Android.bp \
    cts/hostsidetests/scopedstorage/libs/ScopedStorageTestLib/Android.bp \
    cts/hostsidetests/securitybulletin/Android.bp \
    cts/hostsidetests/securitybulletin/securityPatch/Bug-115739809/Android.bp \
    cts/hostsidetests/securitybulletin/test-apps/launchanywhere/Android.bp \
    cts/hostsidetests/stagedinstall/Android.bp \
    cts/hostsidetests/statsdatom/Android.bp \
    cts/hostsidetests/statsdatom/apps/adpfapp/Android.bp \
    cts/hostsidetests/statsdatom/apps/expressloghelperapp/Android.bp \
    cts/hostsidetests/statsdatom/apps/statsdapp/Android.bp \
    cts/hostsidetests/utils/ \
    cts/tests/PhotoPicker/lib/Android.bp \
    cts/tests/accessibility/ \
    cts/tests/accessibilityservice/Android.bp \
    cts/tests/accessibilityservice/test-apps/ \
    cts/tests/app/app/Android.bp \
    cts/tests/app/shared/Android.bp \
    cts/tests/appsearch/testutils/Android.bp \
    cts/tests/camera/Android.bp \
    cts/tests/camera/libctscamera2jni/Android.bp \
    cts/tests/camera/propertyTestApp/Android.bp \
    cts/tests/camera/utils/Android.bp \
    cts/tests/core/runner-axt/Android.bp \
    cts/tests/devicestate/ \
    cts/tests/fragment/Android.bp \
    cts/tests/framework/base/biometrics/ \
    cts/tests/framework/base/windowmanager/Android.bp \
    cts/tests/framework/base/windowmanager/jetpack/ \
    cts/tests/framework/base/windowmanager/shared/Android.bp \
    cts/tests/framework/base/windowmanager/test-apps/ \
    cts/tests/framework/base/windowmanager/util/ \
    cts/tests/input/ \
    cts/tests/inputmethod/mockime/Android.bp \
    cts/tests/jdwp/runner/ \
    cts/tests/mediapc/common/Android.bp \
    cts/tests/mediapc/requirements/Android.bp \
    cts/tests/mediaprovider/Android.bp \
    cts/tests/mediaprovider/MediaProviderTestHelper/Android.bp \
    cts/tests/mediaprovider/app/GalleryTestApp/Android.bp \
    cts/tests/mediaprovider/preconditions/Android.bp \
    cts/tests/net/Android.bp \
    cts/tests/security/Android.bp \
    cts/tests/sensor/Android.bp \
    cts/tests/surfacecontrol/surfacevalidator/Android.bp \
    cts/tests/tests/companion/Android.bp \
    cts/tests/tests/companion/AssociationRevokedTestApp/Android.bp \
    cts/tests/tests/companion/CompanionDeviceTestApp/Android.bp \
    cts/tests/tests/content/HelloWorldApp/Android.bp \
    cts/tests/tests/hardware/ \
    cts/tests/tests/keystore/Android.bp \
    cts/tests/tests/media/Android.bp \
    cts/tests/tests/media/common/Android.bp \
    cts/tests/tests/media/projection/common/Android.bp \
    cts/tests/tests/media/projection/helper/Android.bp \
    cts/tests/tests/print/printTestUtilLib/Android.bp \
    cts/tests/tests/provider/ \
    cts/tests/tests/security/Android.bp \
    cts/tests/tests/security/CameraPermissionTestApp/Android.bp \
    cts/tests/tests/security/SplitBluetoothPermissionTestApp/Android.bp \
    cts/tests/tests/security/jni/Android.bp \
    cts/tests/tests/security/testdata/ \
    cts/tests/tests/telecom-apps/ \
    cts/tests/tests/telecom-cuj/Android.bp \
    cts/tests/tests/telecom/ \
    cts/tests/tests/telecom2/Android.bp \
    cts/tests/tests/telecom3/Android.bp \
    cts/tests/tests/telephony/current/mockmodem/Android.bp \
    cts/tests/tests/telephony/current/src/android/telephony/cts/util/Android.bp \
    cts/tests/tests/time/shell_utils/Android.bp \
    cts/tests/tests/uprobestats/jni/Android.bp \
    cts/tests/tests/view/Android.bp \
    cts/tests/tests/view/jni/Android.bp \
    cts/tests/tests/virtualdevice/common/Android.bp \
    cts/tests/tests/widget/ \
    development/samples/AconfigDemo/Android.bp \
    development/samples/ApiDemos/Android.bp \
    development/samples/BusinessCard/Android.bp \
    development/samples/Home/Android.bp \
    development/samples/SceneTransitionLayoutDemo/Android.bp \
    packages/services/display_safety/reference/harry-vehicle-data-grpc/Android.bp \
    packages/services/display_safety/service/vehicledata/sdv_vehicledata_catalog_v1/Android.bp \
    platform_testing/tests/apphealth/ \
    platform_testing/tests/automotive/health/dial/ \
    platform_testing/tests/automotive/health/rules/Android.bp \
    platform_testing/tests/display/hcct/atest_wrapper/Android.bp \
    platform_testing/tests/display/hcct/utils/Android.bp \
    platform_testing/tests/display/igt/Android.bp \
    platform_testing/tests/example/instrumentation/Android.bp \
    platform_testing/tests/example/native/Android.bp \
    platform_testing/tests/functional/devicehealthchecks/Android.bp \
    platform_testing/tests/functional/downloadapp/Android.bp \
    platform_testing/tests/functional/overviewtests/Android.bp \
    platform_testing/tests/functional/permission/Android.bp \
    platform_testing/tests/functional/testapks/permissiontestappmv1/Android.bp \
    platform_testing/tests/health/ \
    platform_testing/tests/jank/ \
    platform_testing/tests/microbenchmarks/LauncherIconsApp/Android.bp \
    platform_testing/tests/microbenchmarks/uibench/Android.bp \
    platform_testing/tests/perf/BootHelperApp/Android.bp \
    platform_testing/tests/perf/PerfTransitionTest/Android.bp \
    platform_testing/tests/perf/PerformanceAppTest/Android.bp \
    platform_testing/tests/perf/PerformanceLaunch/Android.bp \
    platform_testing/tests/perf/PowerPerfTest/Android.bp \
    test/cts-root/Android.bp \
    test/cts-root/tools/


# Huawei provides a single system logical partition. Keep product and
# system_ext inside system, as configured by BoardConfigGsiCommon.mk.
PRODUCT_USE_DYNAMIC_PARTITIONS := true
PRODUCT_USE_DYNAMIC_PARTITION_SIZE := false
PRODUCT_BUILD_BOOT_IMAGE := false
PRODUCT_BUILD_RECOVERY_IMAGE := false
PRODUCT_BUILD_VENDOR_BOOT_IMAGE := false
PRODUCT_BUILD_PVMFW_IMAGE := false
PRODUCT_BUILD_VBMETA_IMAGE := false
PRODUCT_BUILD_SUPER_PARTITION := false
PRODUCT_BUILD_SUPER_EMPTY_IMAGE := false
AB_OTA_UPDATER := false
AB_OTA_PARTITIONS :=

PRODUCT_AAPT_CONFIG := normal
PRODUCT_AAPT_PREF_CONFIG := xxhdpi

# Keep the external vendor property values lower in identity lookup order.
PRODUCT_SYSTEM_PROPERTIES += ro.product.property_source_order=product,system_ext,system,vendor,odm

PRODUCT_PACKAGES += \
    CetusBiometricsOverlay \
    CetusSystemUIOverlay

PRODUCT_COPY_FILES += \
    frameworks/native/data/etc/android.hardware.biometrics.face.xml:$(TARGET_COPY_OUT_PRODUCT)/etc/permissions/android.hardware.biometrics.face.xml

$(call inherit-product, vendor/huawei/cetus/cetus-vendor.mk)
