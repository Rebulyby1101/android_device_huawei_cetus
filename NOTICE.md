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
| `system-linkerconfig.patch` | [AOSP platform/system/linkerconfig, f6b4bd983b909a907cf7e9fae8a6365d827638b6](https://android.googlesource.com/platform/system/linkerconfig/+/f6b4bd983b909a907cf7e9fae8a6365d827638b6) | Apache-2.0, AOSP copyright headers |
| `system-sepolicy.patch` | [LineageOS/android_system_sepolicy, d61fd80832f558d52de026097d30d695634e8b0f](https://github.com/LineageOS/android_system_sepolicy/tree/d61fd80832f558d52de026097d30d695634e8b0f) | Public-domain declaration and warranty terms in [upstream NOTICE](licenses/sepolicy-NOTICE), plus applicable file headers |
| `external-f2fs-tools.patch` | [AOSP platform/external/f2fs-tools, c64468cb6397fb63bded0f549438b472f7e7cf88](https://android.googlesource.com/platform/external/f2fs-tools/+/c64468cb6397fb63bded0f549438b472f7e7cf88) | GPL version 2, Samsung and Google notices. Some affected files also offer LGPL 2.1 under [upstream COPYING](licenses/f2fs-tools-COPYING) |

The F2FS changes cover `fsck/f2fs.h`, `fsck/fsck.c`, `fsck/mount.c`, `include/f2fs_fs.h`, `mkfs/f2fs_format.c` and `mkfs/f2fs_format_main.c`. The upstream COPYING and per-file headers define each file's terms. Distributions containing these modified tools need the matching source baseline and patch. The Apache license text is retained in [LICENSE](LICENSE), and the upstream notice files are reproduced verbatim under `licenses/`.

F2FS 修改涉及 `fsck/f2fs.h`、`fsck/fsck.c`、`fsck/mount.c`、`include/f2fs_fs.h`、`mkfs/f2fs_format.c` 与 `mkfs/f2fs_format_main.c`。各文件适用条款以原始 COPYING 和文件头为准。分发这些修改后的工具时，应提供对应源码基线及补丁。Apache 许可原文保存在 [LICENSE](LICENSE)，上游声明原文保存在 `licenses/`。

## Recovery and kernel / Recovery 与内核

OrangeFox recovery and vendor revisions are recorded in [`recovery/orangefox-release.json`](recovery/orangefox-release.json). The recovery core is pinned to `a120c3f76faa1f436acb52aa51467e7dfba0a236`, and vendor/recovery to `7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe`. Their source notices include the Team Win and OrangeFox contributors, with GPLv3-or-later declarations on the OrangeFox core and scripts concerned. Individual bundled libraries and prebuilt components retain their own terms. See the [recovery NOTICE](https://gitlab.com/OrangeFox/bootable/Recovery/-/blob/a120c3f76faa1f436acb52aa51467e7dfba0a236/NOTICE) and [vendor foxstart.sh](https://gitlab.com/OrangeFox/vendor/recovery/-/blob/7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe/FoxExtras/sbin/foxstart.sh).

OrangeFox recovery 与 vendor 修订记录在 [`recovery/orangefox-release.json`](recovery/orangefox-release.json) 中。recovery 核心固定为 `a120c3f76faa1f436acb52aa51467e7dfba0a236`，vendor/recovery 固定为 `7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe`。相关源码声明保留 Team Win 与 OrangeFox 贡献者署名，所涉及的 OrangeFox 核心及脚本声明 GPLv3 或更新版本。附带库和预编译组件各自适用其许可。对应原文见 [recovery NOTICE](https://gitlab.com/OrangeFox/bootable/Recovery/-/blob/a120c3f76faa1f436acb52aa51467e7dfba0a236/NOTICE) 和 [vendor foxstart.sh](https://gitlab.com/OrangeFox/vendor/recovery/-/blob/7a8bd2f9e85df6a9de089cfcdb1ce13568dcdbfe/FoxExtras/sbin/foxstart.sh)。

The input and display patch `recovery/patches/input-display.patch` is extracted verbatim from the local integration patch `mate50-port/tools/patches/orangefox-recovery-storage.patch`, which is kept outside this repository for the pinned OrangeFox core `a120c3f76faa1f436acb52aa51467e7dfba0a236`. It includes changes to `minuitwrp/events.cpp`, `minuitwrp/graphics.cpp` and `minuitwrp/graphics_drm.cpp`, plus the two `minuitwrp/tests/*.py` regression tests. The patch retains the applicable original per-file licenses and author notices, including Android Open Source Project, Team Win and OrangeFox attribution. The three C++ source headers carry Apache-2.0 notices. Codex performed the cetus integration and patch packaging.

输入与显示补丁 `recovery/patches/input-display.patch` 从本地集成补丁 `mate50-port/tools/patches/orangefox-recovery-storage.patch` 逐字提取，该补丁保存在本仓库之外，面向已固定的 OrangeFox core `a120c3f76faa1f436acb52aa51467e7dfba0a236`，包含 `minuitwrp/events.cpp`、`minuitwrp/graphics.cpp`、`minuitwrp/graphics_drm.cpp` 的修改及两个 `minuitwrp/tests/*.py` 回归测试。补丁沿用各文件原有许可和作者声明，保留 Android Open Source Project、Team Win 与 OrangeFox 的署名。三个 C++ 源文件的文件头采用 Apache-2.0 声明。Codex 负责 cetus 集成与补丁打包。

The recovery framework manifest at `recovery/root/system/etc/vintf/manifest.xml` copies the single `android.hidl.manager@1.2::IServiceManager/default` HAL entry from `vintfdata/manifest.xml` in TeamWin/android_system_libhidl at commit `04ba2ded0f31a9aabc8113ca24b712375225e742`, under Apache-2.0. Codex maintains the cetus-specific selection and integration. Upstream Android Open Source Project and Team Win contributors retain their attribution. The source project supplies the Apache license in its NOTICE. [Source manifest](https://github.com/TeamWin/android_system_libhidl/blob/04ba2ded0f31a9aabc8113ca24b712375225e742/vintfdata/manifest.xml) · [Upstream NOTICE](https://github.com/TeamWin/android_system_libhidl/blob/04ba2ded0f31a9aabc8113ca24b712375225e742/NOTICE)

Recovery 框架清单 `recovery/root/system/etc/vintf/manifest.xml` 仅提取 TeamWin/android_system_libhidl 提交 `04ba2ded0f31a9aabc8113ca24b712375225e742` 的 `vintfdata/manifest.xml` 中的 `android.hidl.manager@1.2::IServiceManager/default` HAL 条目，采用 Apache-2.0。Codex 维护面向 cetus 的条目选取与集成，保留上游 Android Open Source Project 与 Team Win 贡献者署名。来源项目的 NOTICE 提供 Apache 许可原文。[来源 manifest](https://github.com/TeamWin/android_system_libhidl/blob/04ba2ded0f31a9aabc8113ca24b712375225e742/vintfdata/manifest.xml) · [上游 NOTICE](https://github.com/TeamWin/android_system_libhidl/blob/04ba2ded0f31a9aabc8113ca24b712375225e742/NOTICE)

Huawei kernel source, the MAS supplementary source, BakaSU, compiler provenance and certificate origin are recorded by the [kernel repository](https://github.com/Lazyberry125/android_kernel_huawei_cetus). Factory binaries and their per-file extraction hashes are recorded by `proprietary-files.txt` and the [vendor repository](https://github.com/Lazyberry125/android_vendor_huawei_cetus). Those components retain Huawei, Qualcomm and other original licensors' applicable rights and notices.

Huawei 内核源码、MAS 补充源码、BakaSU、编译器和证书来源记录在[内核仓库](https://github.com/Lazyberry125/android_kernel_huawei_cetus)中。原厂二进制及提取哈希记录在 `proprietary-files.txt` 和 [vendor 仓库](https://github.com/Lazyberry125/android_vendor_huawei_cetus)中。相关组件继续适用 Huawei、Qualcomm 及其他原始许可方的权利与声明。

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
