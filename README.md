# Huawei Mate 50 device tree / 华为 Mate 50 设备树

[English](#english) | [简体中文](#简体中文) | [Attribution / 来源与许可](NOTICE.md)

<a id="english"></a>
## English

Device configuration for Huawei Mate 50 CET-AL00 (`cetus`, Qualcomm SM8475 / `taro`), maintained by Codex for the LineageOS `lineage-24.0` bring-up.

### Device information

| Item | Value |
| --- | --- |
| Model | Huawei Mate 50 CET-AL00 |
| Device / platform | `cetus` / `taro` |
| SoC | Qualcomm SM8475 |
| Factory baseline | HarmonyOS 4.0.0.128(C00E116), Android 12 vendor, API 31 |
| Kernel baseline | Huawei Linux 5.10.136 |
| Display configuration | 1224 × 2700, density 520 |
| Recovery target | OrangeFox R12.1, `recovery_ramdisk` |

### Bring-up status

| Component | Current state |
| --- | --- |
| LineageOS 24 | `systemimage` compilation in progress |
| Vendor compatibility | Factory API 31 vendor retained, VNDK 31 runtime packaged through the vendor repository |
| Fingerprint / face | Framework bridges and overlays included, LineageOS device validation pending |
| Kernel | `plain` and BakaSU builds and 431-module ABI checks passed, device boot validation pending |
| OrangeFox | R12.1 flashed. Three 10-minute passive captures beginning at 20:49:44, 21:31:16 and 22:15:18 +08:00 each retained DRM DPMS Off with no input event. A diagnostic begun at 20:18:25 logged one KEY_POWER down/up pair while brightness was 0, with the event source undetermined. The reported automatic wake remains unresolved. Manual touch and physical-key checks pending |

The system product inherits the ARM64 GSI configuration and builds `system.img` with product and system_ext content inside the system partition. Boot, recovery, vendor_boot, pvmfw, vbmeta, super image and A/B OTA generation are disabled in this product configuration. Kernel and recovery builds use their own workflows.

### Source layout

| Path | Content |
| --- | --- |
| `BoardConfig.mk`, `device.mk`, `lineage_cetus.mk` | Board and product configuration |
| `apply-patches.sh`, `patches/lineage24/` | Platform compatibility and build-host patches |
| `overlay/`, `system.prop` | Framework, SystemUI and display configuration |
| `extract-files.py`, `proprietary-files.txt` | LineageOS extract-utils entry point and pinned factory file list |
| `sepolicy/` | Factory API 31 policy compatibility |
| `recovery/`, `twrp_cetus.mk` | OrangeFox configuration, hardware initialization and persistent logging |

Companion repositories provide the vendor files, standalone kernel build support and local manifest. Access to the private repositories requires GitHub authorization.

- [android_vendor_huawei_cetus](https://github.com/Lazyberry125/android_vendor_huawei_cetus)
- [android_kernel_huawei_cetus](https://github.com/Lazyberry125/android_kernel_huawei_cetus)
- [mate50-lineageos24-manifest](https://github.com/Lazyberry125/mate50-lineageos24-manifest)

### Build the system image

Initialize the LineageOS source tree and synchronize the Mate 50 repositories using the companion manifest README. From the synchronized source root, run the following commands.

```bash
bash device/huawei/cetus/apply-patches.sh
source build/envsetup.sh
lunch lineage_cetus-trunk_staging-userdebug
m systemimage -j1
```

The output is `out/target/product/cetus/system.img`. Patch baselines and licensing are recorded in [NOTICE.md](NOTICE.md). The patch script verifies already-applied changes on subsequent runs.

### Recovery integration

`recovery/orangefox-release.json` pins the OrangeFox R12.1 recovery and vendor commits. The recovery configuration retains the device's separate kernel and DTB layout and targets `recovery_ramdisk`. Hardware startup scripts load the matching factory modules, initialize touch, USB, power and thermal devices, and save boot diagnostics under `/log/twrp/<boot_id>/`.

Apply the input and display fixes before building recovery. From the synchronized source root, run the following command.

```bash
bash device/huawei/cetus/recovery/apply-input-display-patch.sh
```

The optional `SOURCE_DIR` argument selects the Android/OrangeFox source root containing `bootable/recovery`. With no argument, the script derives that root from its `device/huawei/cetus/recovery/` location. For a separately checked-out device tree, use `bash /path/to/android_device_huawei_cetus/recovery/apply-input-display-patch.sh /path/to/source`. The script checks and applies each of the five files separately, verifies already-applied changes with a reverse check, and stops on a conflict.

`recovery/patches/input-display.patch` targets OrangeFox core `a120c3f76faa1f436acb52aa51467e7dfba0a236`. Its five diffs are copied verbatim from the local integration patch `mate50-port/tools/patches/orangefox-recovery-storage.patch`, which is kept outside this repository, and cover `minuitwrp/events.cpp`, `minuitwrp/graphics.cpp`, `minuitwrp/graphics_drm.cpp`, `minuitwrp/tests/events_protocol_a_test.py` and `minuitwrp/tests/graphics_blank_test.py`. The input changes handle Huawei THP/input_mt_wrapper Protocol-A events and filter empty Protocol-A frames to prevent spurious activity. The display changes skip DRM submissions while blanked and preserve the drawing surface when presentation fails.

The R12.1 ramdisk flashed on December 18, 2026 has SHA-256 `83926e3f5a56ba73114b559ee81fa82b83da7fbdd7a1d68ef194c4634402ef79`, verified by reading back the entire partition. The software-evdev screen regression (`sendevent`) recorded a 180-second idle interval at brightness `0`, ignored 20 empty Protocol-A frames and completed three injected power-key wake cycles. A separate five-minute live, read-only idle sample on December 18 recorded brightness `0` in all 60 samples. A no-CLI ten-minute observation beginning with DRM DPMS Off recorded 600 one-second samples with no state transition or input event. A second passive capture from 21:31:16 to 21:41:27 +08:00 also recorded 600 samples, all with brightness `0`, DRM DPMS Off and the connector disabled. Its raw input log contained no key or touch events. The user-reported spontaneous wake did not reproduce. Evidence is stored under `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/passive-wake-20261218-213116-227771/`. A second ten-minute capture began after one short synthetic `KEY_POWER` press at 21:10:14 +08:00. Brightness changed from 5000 to 5 after about 60 seconds, then DRM entered DPMS Off with the connector disabled after about 62 seconds. The display stayed Off for the remaining samples. Raw input logging recorded only the injected KEY_POWER down/up and no touch events. `actual_brightness` remained `0` even while configured brightness was 5000 and DRM was On/enabled, so this sysfs value cannot verify physical panel luminance. Evidence is stored outside this repository under `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/no-gui-10min-20261218/` and `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/continuous-wake-timeout-20261218-211013-296482/`. A separate 120-second boot observation passed with a stable recovery PID, USB `configured`, battery `100`, available temperature readings and running crypto services. The screen timeout is 60 seconds. Manual touch and physical power-key verification remain pending.
The third passive ten-minute capture ran from 22:15:18 to 22:25:29 +08:00. All 600 one-second samples retained configured brightness `0`, DRM DPMS Off and a disabled connector, and the input log contained no key or touch event. Its report is stored under `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/passive-wake-long-20261218-221518/`.

A diagnostic begun at 20:18:25 recorded one `/dev/input/event1` `KEY_POWER` down/up pair at device uptimes 12870.867 and 12871.040 while configured brightness was `0`, followed by touch ABS events at uptime 12872.002. The capture does not identify whether the key event came from manual input or the device.

Factory data decryption remains pending. A bounded, isolated `Decrypt_DE` probe reached KeyMint and returned error `-33`. The existing encrypted DE key files and the recovery diagnostic marker were verified after the probe.

The first boot after flashing unexpectedly returned to Android. The cause remains under investigation, and no panic stack has been captured. The factory Android vendor baseline remains part of the recovery integration.

### Attribution and licenses

The project's original Apache-2.0-marked configuration and support code use [LICENSE](LICENSE). Platform patches retain their target files' applicable terms. F2FS patches include GPLv2-covered code, with the upstream per-file LGPL alternatives recorded in the bundled COPYING file. Extracted factory components retain their original rights and notices. [NOTICE.md](NOTICE.md) records the actual upstream revisions, component licenses and research references.

The specification table and build sections follow the documentation conventions of comparable LineageOS device repositories. The README structure reference is [LineageOS/android_device_xiaomi_cupid](https://github.com/LineageOS/android_device_xiaomi_cupid).

<a id="简体中文"></a>
## 简体中文

本仓库为 Huawei Mate 50 CET-AL00（设备代号 `cetus`，Qualcomm SM8475 / `taro`）提供设备配置，由 Codex 维护，用于 LineageOS `lineage-24.0` 移植。

### 设备信息

| 项目 | 内容 |
| --- | --- |
| 型号 | Huawei Mate 50 CET-AL00 |
| 设备代号 / 平台 | `cetus` / `taro` |
| 处理器 | Qualcomm SM8475 |
| 原厂基线 | HarmonyOS 4.0.0.128(C00E116)，Android 12 vendor，API 31 |
| 内核基线 | Huawei Linux 5.10.136 |
| 显示配置 | 1224 × 2700，密度 520 |
| Recovery 目标 | OrangeFox R12.1，`recovery_ramdisk` |

### 移植状态

| 组件 | 当前进展 |
| --- | --- |
| LineageOS 24 | 正在编译 `systemimage` |
| Vendor 兼容 | 沿用原厂 API 31 vendor，由 vendor 仓库打包 VNDK 31 运行库 |
| 指纹 / 人脸 | 已包含框架桥接与覆盖配置，等待 LineageOS 实机验证 |
| 内核 | 普通版与 BakaSU 版编译及 431 个模块 ABI 检查通过，实机启动待验证 |
| OrangeFox | R12.1 已刷入。20:49:44、21:31:16 与 22:15:18 +08:00 开始的三次 10 分钟纯被动监测均保持 DRM DPMS Off，且未记录输入事件。20:18:25 开始的诊断采样另记录到一次 KEY_POWER down/up，事件来源待确认。用户反馈的自动亮屏原因仍待定位。人工触摸和实体按键待验证 |

系统产品继承 ARM64 GSI 配置，在 `system.img` 中包含 product 与 system_ext 内容。当前产品配置关闭 boot、recovery、vendor_boot、pvmfw、vbmeta、super 镜像及 A/B OTA 的生成。内核与 Recovery 使用各自的构建流程。

### 仓库结构

| 路径 | 内容 |
| --- | --- |
| `BoardConfig.mk`、`device.mk`、`lineage_cetus.mk` | 主板与产品配置 |
| `apply-patches.sh`、`patches/lineage24/` | 平台兼容与构建主机补丁 |
| `overlay/`、`system.prop` | 框架、SystemUI 与显示配置 |
| `extract-files.py`、`proprietary-files.txt` | LineageOS extract-utils 入口与固定哈希的原厂文件清单 |
| `sepolicy/` | 原厂 API 31 策略兼容配置 |
| `recovery/`、`twrp_cetus.mk` | OrangeFox 配置、硬件初始化与持久日志 |

配套仓库分别提供 vendor 文件、独立内核构建支持与本地清单。访问私有仓库需要 GitHub 授权。

- [android_vendor_huawei_cetus](https://github.com/Lazyberry125/android_vendor_huawei_cetus)
- [android_kernel_huawei_cetus](https://github.com/Lazyberry125/android_kernel_huawei_cetus)
- [mate50-lineageos24-manifest](https://github.com/Lazyberry125/mate50-lineageos24-manifest)

### 构建系统镜像

按照配套 manifest 仓库的 README 初始化 LineageOS 源码并同步 Mate 50 仓库。随后在源码根目录执行以下命令。

```bash
bash device/huawei/cetus/apply-patches.sh
source build/envsetup.sh
lunch lineage_cetus-trunk_staging-userdebug
m systemimage -j1
```

输出为 `out/target/product/cetus/system.img`。补丁基线与许可记录在 [NOTICE.md](NOTICE.md) 中。再次运行补丁脚本时，会校验已经应用的修改。

### Recovery 集成

`recovery/orangefox-release.json` 固定 OrangeFox R12.1 的 recovery 与 vendor 提交。Recovery 配置沿用设备独立的内核和 DTB 布局，目标分区为 `recovery_ramdisk`。硬件启动脚本负责加载匹配的原厂模块，初始化触摸、USB、电源与温度节点，并将启动日志保存到 `/log/twrp/<boot_id>/`。

构建 Recovery 前，在已同步的源码根目录运行输入与显示补丁入口。

```bash
bash device/huawei/cetus/recovery/apply-input-display-patch.sh
```

可选参数 `SOURCE_DIR` 指定包含 `bootable/recovery` 的 Android/OrangeFox 源码根目录。省略参数时，脚本从自身所在的 `device/huawei/cetus/recovery/` 路径推导根目录。设备树独立检出时可执行 `bash /path/to/android_device_huawei_cetus/recovery/apply-input-display-patch.sh /path/to/source`。脚本逐个检查并应用五个文件，对已应用内容执行反向检查，遇到冲突立即停止。

`recovery/patches/input-display.patch` 面向 OrangeFox core `a120c3f76faa1f436acb52aa51467e7dfba0a236`，逐字提取自本地集成补丁 `mate50-port/tools/patches/orangefox-recovery-storage.patch` 的五个 diff，该补丁保存在本仓库之外，覆盖 `minuitwrp/events.cpp`、`minuitwrp/graphics.cpp`、`minuitwrp/graphics_drm.cpp`、`minuitwrp/tests/events_protocol_a_test.py` 和 `minuitwrp/tests/graphics_blank_test.py`。输入修复处理 Huawei THP/input_mt_wrapper 的 Protocol-A 事件，并过滤空 Protocol-A 帧，避免伪活动。显示修复在 blank 期间跳过 DRM 提交，并在显示提交失败时保留当前绘图面。

2026 年 12 月 18 日刷入的 R12.1 ramdisk 的 SHA-256 为 `83926e3f5a56ba73114b559ee81fa82b83da7fbdd7a1d68ef194c4634402ef79`，已通过整分区读回核对。软件 evdev 屏幕回归（`sendevent`）记录了连续 180 秒亮度为 `0`，忽略 20 组空 Protocol-A 帧，并完成三轮注入电源键唤醒。2026 年 12 月 18 日另一次五分钟实时只读熄屏采样中，60 次背光亮度读数均为 `0`。21:31:16 至 21:41:27 +08:00 完成第二次 10 分钟纯被动熄屏监测，600 次一秒样本均保持亮度设定 `0`、DRM DPMS Off 和 connector disabled，输入日志未记录按键或触摸事件。用户反馈的自行亮屏本轮未复现，证据位于 `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/passive-wake-20261218-213116-227771/`。另一次 120 秒启动观察通过，Recovery PID 稳定，USB 为 `configured`，电池读数为 `100`，温度可读，加密服务运行正常。屏幕超时已恢复为 60 秒。证据保存在本仓库之外的本地集成工作区路径 `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/listeners-after-reboot/`、`mate50-port/out/verification/orangefox-listeners-live-20261218/` 与 `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/live-readonly-20261218/`。人工触摸与实体电源键验证仍待完成。
第三次 10 分钟纯被动采样于 22:15:18 至 22:25:29 +08:00 进行。600 个一秒样本均保持亮度设定 `0`、DRM DPMS Off 和 connector disabled，输入日志没有按键或触摸事件。报告保存在 `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/passive-wake-long-20261218-221518/`。

20:18:25 开始的诊断采样在设备 uptime 12870.867 与 12871.040 记录到 `/dev/input/event1` 的 `KEY_POWER` down/up，事件发生时亮度设定为 `0`，随后 uptime 12872.002 出现触摸 ABS 数据。现有记录无法确定该电源键事件来自人工操作还是设备上报。

原厂 data 解密仍待完成。独立限时 `Decrypt_DE` 探针已访问 KeyMint 并返回 `-33`。探测后已核验现有加密 DE 密钥文件和 Recovery 诊断 marker。

第一次刷入后的启动曾异常返回 Android，原因仍待定位，尚未取得 panic 栈。Recovery 集成继续使用上述原厂 Android vendor 基线。

### 来源与许可

本项目自行编写且标记为 Apache-2.0 的配置与支持代码采用 [LICENSE](LICENSE)。平台补丁继续适用目标文件的原有许可。F2FS 补丁涉及 GPLv2 代码，其部分文件的 LGPL 双重许可按随附 COPYING 文件记录。原厂提取组件保留原始权利与声明。[NOTICE.md](NOTICE.md) 列出实际使用的上游提交、组件许可及研究参考。

设备规格表与构建章节参考同类 LineageOS 设备仓库的文档结构。README 排版参考为 [LineageOS/android_device_xiaomi_cupid](https://github.com/LineageOS/android_device_xiaomi_cupid)。
