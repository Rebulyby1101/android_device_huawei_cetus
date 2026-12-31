# Attribution and licenses / 来源与许可

## English

Codex maintains the Mate 50 integration and its original support files. The top-level Apache License 2.0 applies to original files carrying the Apache-2.0 identifier and to original documentation. Existing upstream copyrights, license headers and component terms continue to apply to the material they cover.

The patches in `patches/lineage24/` modify the following source baselines. The patch files record the changed code and upstream context. Their base commits identify the source needed to inspect and reproduce each modification.

## 简体中文

Codex 维护 Mate 50 集成及自行编写的支持文件。顶层 Apache License 2.0 适用于标有 Apache-2.0 的原创文件及原创文档。原有上游版权、文件头与组件条款继续适用于对应内容。

`patches/lineage24/` 中的补丁基于下表源码修订，记录了修改内容及上游上下文。基线提交用于核对来源并复现修改。

The six new `HuaweiFace*` and `HuaweiUdfpsController` bridge classes in `frameworks-base.patch` are original Codex contributions under Apache-2.0. Existing framework files retain their upstream copyright headers.

`frameworks-base.patch` 新增的六个 `HuaweiFace*`、`HuaweiUdfpsController` 桥接类由 Codex 编写，采用 Apache-2.0。原有 framework 文件保留其上游版权头。

## Platform patch sources / 平台补丁来源

| Patch / 补丁 | Source and base commit / 来源与基线提交 | Applicable notices / 适用声明 |
| --- | --- | --- |
| `build-blueprint.patch` | [AOSP platform/build/blueprint, 7f2058de8155b05ea3c3f8317d33bfe732cacf8b](https://android.googlesource.com/platform/build/blueprint/+/7f2058de8155b05ea3c3f8317d33bfe732cacf8b) | Apache-2.0, Google copyright headers |
| `build-soong.patch` | [LineageOS/android_build_soong, e25cd8c9937ec7a739a209a310986064d4785dce](https://github.com/LineageOS/android_build_soong/tree/e25cd8c9937ec7a739a209a310986064d4785dce) | Apache-2.0, Google copyright headers |
| `build-make.patch` | [LineageOS/android_build, 90d006387398ae6899145e6531a304500cfa0f70](https://github.com/LineageOS/android_build/tree/90d006387398ae6899145e6531a304500cfa0f70) | Apache-2.0, Google copyright headers |
| `frameworks-base.patch` | [LineageOS/android_frameworks_base, 2b6dce09677a79238196ffb0dbb7d1ccd8243abe](https://github.com/LineageOS/android_frameworks_base/tree/2b6dce09677a79238196ffb0dbb7d1ccd8243abe) | Apache-2.0 on affected platform files, AOSP and existing contributor notices preserved. [Upstream NOTICE](licenses/frameworks-base-NOTICE) |
| `system-core.patch` | [LineageOS/android_system_core, 65d661b1a536701e8b118be4e9728d7b5ca727c9](https://github.com/LineageOS/android_system_core/tree/65d661b1a536701e8b118be4e9728d7b5ca727c9) | Apache-2.0, applicable upstream notices |
| `system-linkerconfig.patch` | [AOSP platform/system/linkerconfig, f6b4bd983b909a907cf7e9fae8a6365d827638b6](https://android.googlesource.com/platform/system/linkerconfig/+/f6b4bd983b909a907cf7e9fae8a6365d827638b6) | Apache-2.0, AOSP copyright headers |
| `system-sepolicy.patch` | [LineageOS/android_system_sepolicy, d61fd80832f558d52de026097d30d695634e8b0f](https://github.com/LineageOS/android_system_sepolicy/tree/d61fd80832f558d52de026097d30d695634e8b0f) | Public-domain declaration and warranty terms in [upstream NOTICE](licenses/sepolicy-NOTICE), plus applicable file headers |
| `external-f2fs-tools.patch` | [AOSP platform/external/f2fs-tools, c64468cb6397fb63bded0f549438b472f7e7cf88](https://android.googlesource.com/platform/external/f2fs-tools/+/c64468cb6397fb63bded0f549438b472f7e7cf88) | GPL version 2, Samsung and Google notices. Some affected files also offer LGPL 2.1 under [upstream COPYING](licenses/f2fs-tools-COPYING) |

The F2FS changes cover `fsck/f2fs.h`, `fsck/fsck.c`, `fsck/mount.c`, `include/f2fs_fs.h`, `mkfs/f2fs_format.c` and `mkfs/f2fs_format_main.c`. The upstream COPYING and per-file headers define each file's terms. Distributions containing these modified tools need the matching source baseline and patch. The Apache license text is retained in [LICENSE](LICENSE), and the upstream notice files are reproduced verbatim under `licenses/`.

F2FS 修改涉及 `fsck/f2fs.h`、`fsck/fsck.c`、`fsck/mount.c`、`include/f2fs_fs.h`、`mkfs/f2fs_format.c` 与 `mkfs/f2fs_format_main.c`。各文件适用条款以原始 COPYING 和文件头为准。分发这些修改后的工具时，应提供对应源码基线及补丁。Apache 许可原文保存在 [LICENSE](LICENSE)，上游声明原文保存在 `licenses/`。

## Recovery host tools and source patches / Recovery 主机工具与源码补丁

The original Cetus host tools under `tools/` are maintained by Codex and copied from the integrated `mate50-port/tools/` workflow under Apache-2.0. Their existing headers are retained. The Python import closure consists of `prepare_recovery.py`, `patch_recovery_policy.py`, `check_orangefox_release.py`, `avb_image.py`, `boot_image.py`, `cpio_archive.py`, `elf_file.py`, `recovery_linker.py`, `collect_device.py` and `collect_recovery_crypto.py`. The shell entry points, local manifest and path regression are original Apache-2.0 support files. The published release checker also resolves the device-local default configuration.

`tools/` 下的 cetus 原创主机工具由 Codex 维护，从集成项目 `mate50-port/tools/` 的既有工作流复制，采用 Apache-2.0，并保留原有文件头。Python 导入闭包由上述十个文件组成。Shell 入口、本地清单与路径回归采用原创支持文件的 Apache-2.0 许可。发布版版本检查器补充设备树本地默认配置的路径解析。

The patches below are copied with their existing context, provenance notes and applicable upstream terms. The complete project revisions selected at synchronization are recorded in `.repo/mate50-orangefox-pinned.xml`. The local overrides are supplied by `tools/manifests/cetus-orangefox.xml`. Per-file license and copyright declarations in the corresponding upstream source remain applicable.

下列补丁保留既有上下文、来源说明及适用的上游条款。同步选定的完整项目提交记录在 `.repo/mate50-orangefox-pinned.xml`，本地覆盖项由 `tools/manifests/cetus-orangefox.xml` 提供。对应上游源码中的逐文件许可与版权声明继续适用。

| Files under `tools/patches/` / 补丁文件 | Source baseline / 源码基线 | Terms and attribution / 许可与归属 |
| --- | --- | --- |
| `twrp-system-core-init.patch`, `twrp-system-core-policy.patch`, `twrp-system-core-recovery-runtime.patch`, `twrp-system-core-dmctl.patch` | TeamWin/android_system_core `ac4f36c7eb076ea2c582061a21dfc49eaa71e623` | Apache-2.0, Android Open Source Project and existing contributors |
| `twrp-build-make-init.patch`, `orangefox-build-make.patch` | TeamWin/android_build `1b692e2248609f50a27c48cce53b7445cecdcfc5`. OrangeFox image hooks are adapted from OrangeFox/sync `970a16d68fdf874e9d42cf7c2a5abec55d7cbc7c`, as recorded in the patch header | Apache-2.0 on affected Android build files. Original OrangeFox/sync attribution and patch provenance retained |
| `orangefox-recovery-storage.patch`, `orangefox-recovery-brightness.patch`, `orangefox-recovery-battery.patch`, `orangefox-recovery-cli.patch`, `orangefox-recovery-apex.patch`, `orangefox-recovery-build.patch`, `orangefox-recovery-split.patch`, `orangefox-recovery-fbe-timeout.patch`, `orangefox-recovery-relink.patch` | OrangeFox/bootable/Recovery `a120c3f76faa1f436acb52aa51467e7dfba0a236` | GPL-3.0-or-later and applicable per-file terms, including Apache-2.0 on minuitwrp files. Team Win, OrangeFox and existing contributors. [Original notice](licenses/orangefox-NOTICE) |
| `orangefox-vendor-addons.patch` | OrangeFox/vendor/recovery `7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe` | GPL-3.0-or-later on the affected OrangeFox script, original contributors retained |
| `orangefox-vold-keystore-timeout.patch` | `system/vold` at `a164ba05c5fef288059774a776b2e6e1119957cf` | Apache-2.0, Android Open Source Project and existing contributors |
| `orangefox-f2fs-tools.patch` | `external/f2fs-tools` at `2a83ad1ac78b987352ddbabd0d5f944114910638` | GPLv2 and per-file LGPL-2.1 alternatives where declared, Samsung, Google and existing contributors. [Upstream COPYING](licenses/f2fs-tools-COPYING) |
| `twrp-recovery-storage.patch` | TWRP `bootable/recovery` from the `twrp-12.1` platform manifest, historical source only; not an active recovery target | Applicable GPL and per-file source terms, Team Win and existing contributors |

Local factory images, crypto snapshots, module and shared-library caches, static ARM64 BusyBox and host ADB public keys retain their original ownership and applicable licenses. Users supply these inputs from their own local storage. Their hashes and provenance are recorded by the existing packaging reports.

本地原厂镜像、crypto 快照、模块与共享库缓存、静态 ARM64 BusyBox 和主机 ADB 公钥保留各自原有归属及适用许可，由用户从自己的本地存储提供。既有封装报告记录其哈希与来源。

## Recovery and kernel / Recovery 与内核

OrangeFox recovery and vendor revisions are recorded in [`recovery/orangefox-release.json`](recovery/orangefox-release.json). The recovery core is pinned to `a120c3f76faa1f436acb52aa51467e7dfba0a236`, and vendor/recovery to `7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe`. Their source notices include the Team Win and OrangeFox contributors, with GPLv3-or-later declarations on the OrangeFox core and scripts concerned. Individual bundled libraries and prebuilt components retain their own terms. See the [recovery NOTICE](https://gitlab.com/OrangeFox/bootable/Recovery/-/blob/a120c3f76faa1f436acb52aa51467e7dfba0a236/NOTICE) and [vendor foxstart.sh](https://gitlab.com/OrangeFox/vendor/recovery/-/blob/7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe/FoxExtras/sbin/foxstart.sh).

OrangeFox recovery 与 vendor 修订记录在 [`recovery/orangefox-release.json`](recovery/orangefox-release.json) 中。recovery 核心固定为 `a120c3f76faa1f436acb52aa51467e7dfba0a236`，vendor/recovery 固定为 `7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe`。相关源码声明保留 Team Win 与 OrangeFox 贡献者署名，所涉及的 OrangeFox 核心及脚本声明 GPLv3 或更新版本。附带库和预编译组件各自适用其许可。对应原文见 [recovery NOTICE](https://gitlab.com/OrangeFox/bootable/Recovery/-/blob/a120c3f76faa1f436acb52aa51467e7dfba0a236/NOTICE) 和 [vendor foxstart.sh](https://gitlab.com/OrangeFox/vendor/recovery/-/blob/7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe/FoxExtras/sbin/foxstart.sh)。

The input, display and CLI patch `recovery/patches/input-display.patch` combines eleven file diffs targeting OrangeFox core `a120c3f76faa1f436acb52aa51467e7dfba0a236`. It includes the five minuitwrp file diffs from `mate50-port/tools/patches/orangefox-recovery-storage.patch`, the brightness-function diff from `mate50-port/tools/patches/orangefox-recovery-brightness.patch` and five CLI file diffs from `mate50-port/tools/patches/orangefox-recovery-cli.patch`. The CLI files are `gui/gui.cpp`, `gui/action.cpp`, `gui/objects.hpp`, `openrecoveryscript.cpp` and `openrecoveryscript.hpp`. The three minuitwrp C++ source headers declare Apache-2.0. The `twrp-functions.cpp` header declares GPL-3.0-or-later and credits bigbiff/Dees_Troy, TeamWin and OrangeFox. The two minuitwrp regression tests retain their per-file terms. All five CLI source headers declare GPL-3.0-or-later and credit TeamWin, including bigbiff/Dees_Troy in the GUI files. OrangeFox copyright notices also appear in `gui/gui.cpp`, `gui/action.cpp` and both `openrecoveryscript` files. Codex maintains the cetus integration, original brightness bounds and CLI changes that defer batch completion and keep FIFO response closure and listener recovery on the GUI thread. [Original OrangeFox notice and GPLv3 text](licenses/orangefox-NOTICE)

输入、显示与 CLI 补丁 `recovery/patches/input-display.patch` 合并十一个文件差异，目标为 OrangeFox core `a120c3f76faa1f436acb52aa51467e7dfba0a236`。其中包括 `mate50-port/tools/patches/orangefox-recovery-storage.patch` 的五个 minuitwrp 文件差异、`mate50-port/tools/patches/orangefox-recovery-brightness.patch` 的亮度函数差异，以及 `mate50-port/tools/patches/orangefox-recovery-cli.patch` 的五个 CLI 文件差异。CLI 文件为 `gui/gui.cpp`、`gui/action.cpp`、`gui/objects.hpp`、`openrecoveryscript.cpp` 和 `openrecoveryscript.hpp`。三个 minuitwrp C++ 文件的文件头声明 Apache-2.0。`twrp-functions.cpp` 文件头声明 GPL-3.0-or-later，并保留 bigbiff/Dees_Troy、TeamWin 与 OrangeFox 署名。两个 minuitwrp 回归测试沿用其逐文件条款。五个 CLI 源文件的文件头均声明 GPL-3.0-or-later 并保留 TeamWin 署名，其中 GUI 文件还署名 bigbiff/Dees_Troy。`gui/gui.cpp`、`gui/action.cpp` 及两个 `openrecoveryscript` 文件另有 OrangeFox 版权声明。Codex 维护 cetus 集成、原创亮度边界检查，以及延迟批次完成通知并由 GUI 线程负责 FIFO 响应关闭与监听恢复的 CLI 修改。[OrangeFox 原始声明及 GPLv3 全文](licenses/orangefox-NOTICE)

Codex maintains the cetus status-bar height and side-padding configuration in `recovery/orangefox.mk`. Its panel dimensions, top cutout and rounded-corner measurements come from locally captured Huawei Mate 50 factory display information. The 48-theme-pixel side padding aligns the status content with the existing OrangeFox toolbar. OrangeFox theme source and its original notices retain their applicable licenses.

Codex 维护 `recovery/orangefox.mk` 中 cetus 状态栏高度与左右边距配置。面板尺寸、顶部开孔及圆角参数来自本地采集的 Huawei Mate 50 原厂显示信息。48 个主题像素的左右边距用于对齐现有 OrangeFox 工具栏。OrangeFox 主题源码及原始声明继续适用各自许可。

The recovery framework manifest at `recovery/root/system/etc/vintf/manifest.xml` copies the single `android.hidl.manager@1.2::IServiceManager/default` HAL entry from `vintfdata/manifest.xml` in TeamWin/android_system_libhidl at commit `04ba2ded0f31a9aabc8113ca24b712375225e742`, under Apache-2.0. Codex maintains the cetus-specific selection and integration. Upstream Android Open Source Project and Team Win contributors retain their attribution. The source project supplies the Apache license in its NOTICE. [Source manifest](https://github.com/TeamWin/android_system_libhidl/blob/04ba2ded0f31a9aabc8113ca24b712375225e742/vintfdata/manifest.xml) · [Upstream NOTICE](https://github.com/TeamWin/android_system_libhidl/blob/04ba2ded0f31a9aabc8113ca24b712375225e742/NOTICE)

Recovery 框架清单 `recovery/root/system/etc/vintf/manifest.xml` 仅提取 TeamWin/android_system_libhidl 提交 `04ba2ded0f31a9aabc8113ca24b712375225e742` 的 `vintfdata/manifest.xml` 中的 `android.hidl.manager@1.2::IServiceManager/default` HAL 条目，采用 Apache-2.0。Codex 维护面向 cetus 的条目选取与集成，保留上游 Android Open Source Project 与 Team Win 贡献者署名。来源项目的 NOTICE 提供 Apache 许可原文。[来源 manifest](https://github.com/TeamWin/android_system_libhidl/blob/04ba2ded0f31a9aabc8113ca24b712375225e742/vintfdata/manifest.xml) · [上游 NOTICE](https://github.com/TeamWin/android_system_libhidl/blob/04ba2ded0f31a9aabc8113ca24b712375225e742/NOTICE)

Huawei kernel source, the MAS supplementary source, BakaSU, compiler provenance and certificate origin are recorded by the [kernel repository](https://github.com/Lazyberry125/android_kernel_huawei_cetus). Factory binaries and their per-file extraction hashes are recorded by `proprietary-files.txt` and the [vendor repository](https://github.com/Lazyberry125/android_vendor_huawei_cetus). Those components retain Huawei, Qualcomm and other original licensors' applicable rights and notices.

Huawei 内核源码、MAS 补充源码、BakaSU、编译器和证书来源记录在[内核仓库](https://github.com/Lazyberry125/android_kernel_huawei_cetus)中。原厂二进制及提取哈希记录在 `proprietary-files.txt` 和 [vendor 仓库](https://github.com/Lazyberry125/android_vendor_huawei_cetus)中。相关组件继续适用 Huawei、Qualcomm 及其他原始许可方的权利与声明。

Codex maintains the physical display cutout and corner-radius resources in `overlay/CetusBiometricsOverlay/res/values/config.xml`. The cutout path comes from the locally captured CET-AL00 `4.0.0.128` DisplayDeviceInfo and the corner radius from `hw.config.roundcorner`. The resource definitions follow the Android framework configuration in the synchronized LineageOS source. These device-specific definitions use this repository's Apache-2.0 license.

Codex 维护 `overlay/CetusBiometricsOverlay/res/values/config.xml` 中的物理屏幕开孔与圆角资源。开孔路径来自本地采集的 CET-AL00 `4.0.0.128` DisplayDeviceInfo，圆角半径来自 `hw.config.roundcorner`。资源定义遵循已同步 LineageOS 源码中的 Android 框架配置，设备专用定义采用本仓库的 Apache-2.0 许可。

## Platform and historical patch attribution / 平台及历史补丁归属

OrangeFox R12.1 uses the [minimal TWRP AOSP manifest](https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp/tree/twrp-12.1) as its Android 12.1 base. Only OrangeFox is built. The entries below retain the attribution for shared platform code and archived patches. 下列来源用于平台依赖和历史补丁的版权记录，不是独立 Recovery 构建说明。

- [TeamWin/android_bootable_recovery, 5c3d206a5eeb3d446bcda8248a405a4b278bab5c](https://github.com/TeamWin/android_bootable_recovery/tree/5c3d206a5eeb3d446bcda8248a405a4b278bab5c): TeamWin device input/display, storage and FBE-lock patches, plus shared APEX and relink changes. TeamWin and existing contributors; GPL-3.0-or-later on the modified TWRP core sources, file-specific terms elsewhere. 触控、显示、存储与 FBE 保护补丁保留 TeamWin 及原贡献者署名。
- [TeamWin/android_system_vold, a164ba05c5fef288059774a776b2e6e1119957cf](https://github.com/TeamWin/android_system_vold/tree/a164ba05c5fef288059774a776b2e6e1119957cf): `orangefox-vold-keystore-timeout.patch` also applies to this TeamWin revision; upstream AOSP and TeamWin notices remain applicable. 此补丁用于限制启动等待并保持原厂加密数据锁定，不代表已经支持解密。
- TeamWin `android_system_core` and `android_build` use the revisions in the table above; [android_vendor_twrp, 664ac3aa7a569d28d902734c741a629a59bab32d](https://github.com/TeamWin/android_vendor_twrp/tree/664ac3aa7a569d28d902734c741a629a59bab32d) supplies the recovery product configuration. 其余平台代码和工具遵循各自上游许可。

## Research references / 研究参考

These repositories were supplied or consulted as hardware, integration and documentation references. The patch-source table and pinned component metadata above identify the actual included source baselines. Copyright and license information in each referenced project remains with its authors.

以下仓库作为硬件、集成与文档研究资料，由用户提供或在移植中查阅。实际引入内容的源码基线见上述补丁表及固定组件元数据。各参考项目的版权与许可信息归其原始作者。

| Repository / 仓库 | Subject / 主题 |
| --- | --- |
| [LineageOS/android_device_xiaomi_sm8450-common](https://github.com/LineageOS/android_device_xiaomi_sm8450-common) | Qualcomm device configuration / Qualcomm 设备配置 |
| [LineageOS/android_kernel_xiaomi_sm8450](https://github.com/LineageOS/android_kernel_xiaomi_sm8450) | Qualcomm kernel / Qualcomm 内核 |
| [LineageOS/android_kernel_xiaomi_sm8450-modules](https://github.com/LineageOS/android_kernel_xiaomi_sm8450-modules) | External module layout / 外部模块布局 |
| [LineageOS/android_device_sony_pdx223](https://github.com/LineageOS/android_device_sony_pdx223), [pdx224](https://github.com/LineageOS/android_device_sony_pdx224), [android_kernel_sony_sm8450](https://github.com/LineageOS/android_kernel_sony_sm8450) | Sony SM8450 device and kernel / Sony SM8450 设备与内核 |
| [samsung-sm8450-dev/android_kernel_samsung_sm8450](https://github.com/samsung-sm8450-dev/android_kernel_samsung_sm8450), [samsung-sm8450-kernel](https://github.com/samsung-sm8450-kernel) | Samsung SM8450 kernel references / Samsung SM8450 内核参考 |
| [sm8450-mainline](https://github.com/sm8450-mainline), [yzddmr6/linux-sm8450-liuqin](https://github.com/yzddmr6/linux-sm8450-liuqin) | Mainline SoC research / 主线 SoC 资料 |
| [ymdzq/OrangeFox_Recovery](https://github.com/ymdzq/OrangeFox_Recovery) | User-supplied OrangeFox reference / 用户提供的 OrangeFox 资料 |
| [Wishmasterflo/device_oneplus_opkona](https://github.com/Wishmasterflo/device_oneplus_opkona/tree/b36f6be218f18b7bb720caf8152208fb09666586) | R12.1_V15 reference-image comparison / R12.1_V15 参考镜像比较 |
| [xixiaobei-bei/KernelSU_on_Huawei](https://github.com/xixiaobei-bei/KernelSU_on_Huawei), [Coconutat/android_kernel_huawei_vtr_emui9_KernelSU](https://github.com/Coconutat/android_kernel_huawei_vtr_emui9_KernelSU) | Huawei kernel integration research / Huawei 内核集成资料 |
| [huawei-csl/pto-kernels](https://github.com/huawei-csl/pto-kernels) | Huawei Ascend/PTO operator kernels / Huawei Ascend/PTO 算子内核 |
| [LineageOS/android_device_xiaomi_cupid](https://github.com/LineageOS/android_device_xiaomi_cupid) | README structure / README 结构 |
