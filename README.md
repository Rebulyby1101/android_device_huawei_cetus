# Huawei Mate 50 device tree / 华为 Mate 50 设备树

[English](#english) | [简体中文](#简体中文) | [Attribution / 来源与许可](NOTICE.md)

<a id="english"></a>
## English

Device configuration for Huawei Mate 50 CET-AL00 (`cetus`, Qualcomm SM8475 / `taro`), maintained by Codex for independent community bring-up on LineageOS `lineage-24.0`.

### Device information

| Item | Value |
| --- | --- |
| Model | Huawei Mate 50 CET-AL00 |
| Device / platform | `cetus` / `taro` |
| SoC | Qualcomm SM8475 |
| Factory baseline | HarmonyOS 4.0.0.128(C00E116), Android 12 vendor, API 31 |
| Kernel baseline | Huawei Linux 5.10.136 |
| Display configuration | 1224 × 2700, density 520 |
| Recovery target | OrangeFox R12.1 community / Unofficial, `recovery_ramdisk` |

### Bring-up status

| Component | Current state |
| --- | --- |
| LineageOS 24 | The `systemimage` build was stopped on December 31, 2026 before completion. No final `system.img` was produced, and device acceptance remains pending |
| Vendor compatibility | Factory API 31 vendor retained, VNDK 31 runtime packaged through the vendor repository |
| Fingerprint / face | Framework bridges and overlays included, LineageOS device validation pending |
| Kernel | Both variants with the F2FS read-only quota fix booted factory Android 12 on December 25, 2026. Each passed all 431 factory-module ABI checks and loaded 398 modules. BakaSU ADB root and manager status verified |
| OrangeFox | December 25 R12.1 status-bar, CLI, brightness and torch updates installed. Automated layout, injected touch/key input, CLI and stability checks passed. Physical panel and light confirmation, human-operated touch and keys, credential unlock and final LineageOS 24 pairing remain pending |

The device, kernel-support and proprietary vendor repositories are published on the `lineage-24.0` branch. The system build and on-device acceptance remain incomplete.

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
bash device/huawei/cetus/apply-patches.sh || exit 1
export GOMAXPROCS=2 GOGC=50 GOMEMLIMIT=32GiB GOEXPERIMENT=nosynchashtriemap
unset SOONG_ONLY SOONG_PARTIAL_ANALYSIS
source build/envsetup.sh || exit 1
lunch lineage_cetus-trunk_staging-userdebug || exit 1
[ "$(get_build_var PRODUCT_SHIPPING_API_LEVEL)" = 31 ] || exit 1
m systemimage -j2
```

This example uses two jobs in one output tree. It assumes substantial memory and swap; do not start a second build in the same tree. The output is `out/target/product/cetus/system.img`. Patch baselines and licensing are recorded in [NOTICE.md](NOTICE.md). The patch script verifies already-applied changes on subsequent runs.

The framework overlay carries the factory cutout path `M-36,122l72,0l0,-122l-72,0z` in physical pixels and the captured `rounded_corner_radius=98px`. The path reports a top-center bounding box of x576–648 and y0–122 on the 1224 × 2700 panel. These resources are included in the existing framework-targeted `CetusBiometricsOverlay`. Resource compilation, linking and compiled-value inspection passed with the local AAPT2 prebuilt. The image export validator extracts the installed APK and checks its compiled cutout, corner and biometric resource values. This extraction and resource check passed against small ext4 fixtures for both supported layouts using the compiled APK, debugfs and the Lineage source AAPT2. Final image inclusion, runtime overlay activation and LineageOS screen alignment await the completed build and device boot.

The `system/core` patch imports the factory `/vendor/ueventd.rc`, which supplies the device-node permissions and additional firmware search directory from the API 31 vendor. Read-only inspection of the device confirmed this legacy path. Final cold-boot permissions and HAL startup await the completed LineageOS image.

### Recovery integration

`recovery/orangefox-release.json` pins the OrangeFox R12.1 recovery and vendor commits. The recovery configuration retains the device's separate kernel and DTB layout and targets `recovery_ramdisk`. Hardware startup scripts load the matching factory modules, initialize touch, USB, power and thermal devices, and save boot diagnostics under `/log/twrp/<boot_id>/`.

OrangeFox R12.1 is the only recovery target. The Android platform lunch name and the `twrp` command are compatibility interfaces. Do not flash the generic `recovery.img`; package the Huawei split images first. Keep `/data` locked until factory FBE is verified. Return to Android only from a confirmed working OrangeFox environment.

The new display patch takes the minimum of `battery`, `battery_gauge` and `bk_battery`. Missing or invalid capacities give `--%`. The charging icon requires USB online and both battery statuses to read `Charging`. This does not change charging or establish that the external supply is stable. Do not flash below 50%, with missing readings or with unreliable power.

#### Build from this device tree (OrangeFox R12.1)

The host tools in `tools/` reuse the integrated `mate50-port/tools` implementation. Run on Linux with the Android 12.1 build prerequisites, Python 3.10 or newer, Bash, Git, repo, rsync, patch and lz4 available. Start in the root of a standalone checkout such as `/absolute/path/android_device_huawei_cetus` and replace the absolute source path below.

```bash
device_tree="$(pwd -P)"
source_dir=/absolute/path/orangefox-r12.1
bash "$device_tree/tools/sync_orangefox.sh" "$source_dir" 4
bash "$device_tree/tools/build_recovery.sh" "$source_dir" 1
python3 -B "$device_tree/tools/check_orangefox_release.py" "$source_dir" \
  --release-config "$device_tree/recovery/orangefox-release.json" \
  --device-config "$device_tree/recovery/orangefox.mk"
```

For a device tree already checked out at `device/huawei/cetus` inside an OrangeFox source tree, run from that source root.

```bash
device_tree="$(realpath device/huawei/cetus)"
source_dir="$(pwd -P)"
bash "$device_tree/tools/build_recovery.sh" "$source_dir" 1
```

The product is `twrp_cetus-eng` and the build output is `$source_dir/out/target/product/cetus/recovery.img`. The build entry applies the init, policy, recovery runtime, input, display, CLI, APEX, F2FS and packaging patches with forward and reverse checks. Device files are synchronized to `device/huawei/cetus`. Identical source and destination directories skip synchronization, including symlink aliases, and rsync excludes Git metadata.

`tools/manifests/cetus-orangefox.xml` pins the R12.1 core and vendor together with the tested `system/core`, `system/vold`, `external/f2fs-tools`, `build/make` and `vendor/twrp` revisions. The theme follows the pinned core's gitlink. Synchronization starts from the `twrp-12.1` platform manifest and writes the fully resolved manifest to `$source_dir/.repo/mate50-orangefox-pinned.xml`. Preserve that manifest with the local inputs and output reports to reproduce the remaining platform revisions. The integrated layout retains its embedded copy of the same local manifest.

#### Local packaging inputs

Keep the following inputs in a local directory outside this checkout. The recipe uses the same factory `4.0.0.128` baseline as the existing recovery workflow.

| Local path | Required content |
| --- | --- |
| `capture/images/` | Original full-partition `recovery_ramdisk.img`, `recovery_vendor.img` and `vendor_boot.img`. Factory kernel modules and their dependency metadata are read from these images |
| `capture/properties.json`, `capture/vendor-configs.tar` | Matching factory properties, touch firmware and crypto HAL configuration |
| `factory.sepolicy` | Original audited policy extracted from the matching factory `recovery_vendor.img`. Expected SHA-256 `f1d91da266d142e655202d1f1cc570489fae111006fcdf51ff251b3130660175` |
| `factory-runtime/` | Existing crypto snapshot with `dependencies.json` and its recorded files under the original system/vendor paths |
| `touch-dependencies/` | Complete local ARM64 shared-library dependency cache under `system/lib64`, `vendor/lib64` and `system/lib64/bootstrap` |
| `runtime-busybox` | User-supplied static ARM64 BusyBox with sh, tar, XZ, sha256sum, cp, rm and mkdir applets |
| `adbkey.pub` | One host ADB public-key line |
| Host tools in `source_dir` | `out/host/linux-x86/bin/sepolicy-analyze` and `external/avb/avbtool.py` from the selected Android source tree |

The cache supplies shared libraries. The two captured module-bearing images provide the local factory module snapshot and dependency metadata. Keep private keys, factory images, snapshots, module/library caches, BusyBox binaries and capture logs in the local input or evidence directories. The published tools include `collect_device.py` and `collect_recovery_crypto.py` as Python import dependencies. The packaging command below resolves dependencies from local inputs and fails on an incomplete cache.

Use `device_tree` and `source_dir` from either build example, then replace `inputs` and `output` with local absolute paths. The output directory must be outside the capture directory.

```bash
set -euo pipefail
inputs=/absolute/path/cetus-local-inputs
output=/absolute/path/cetus-recovery-output
mkdir -p "$output/repack-tmp"
export TMPDIR="$output/repack-tmp"
export PYTHONDONTWRITEBYTECODE=1
python3 -B "$device_tree/tools/check_orangefox_release.py" "$source_dir" \
  --release-config "$device_tree/recovery/orangefox-release.json" \
  --device-config "$device_tree/recovery/orangefox.mk" \
  > "$output/release-check.json"
python3 -B "$device_tree/tools/patch_recovery_policy.py" \
  --factory-policy "$inputs/factory.sepolicy" \
  --analyzer "$source_dir/out/host/linux-x86/bin/sepolicy-analyze" \
  --output "$output/recovery.sepolicy" \
  > "$output/policy-generation.json"
python3 -B "$device_tree/tools/prepare_recovery.py" \
  --capture "$inputs/capture" \
  --orangefox-image "$source_dir/out/target/product/cetus/recovery.img" \
  --stock-permissive-policy "$output/recovery.sepolicy" \
  --sepolicy-analyze "$source_dir/out/host/linux-x86/bin/sepolicy-analyze" \
  --dependency-cache "$inputs/touch-dependencies" \
  --crypto-dependencies "$inputs/factory-runtime" \
  --runtime-busybox "$inputs/runtime-busybox" \
  --adb-key "$inputs/adbkey.pub" \
  --avbtool "$source_dir/external/avb/avbtool.py" \
  --output "$output/candidate"
sha256sum "$output/candidate/recovery_ramdisk.img" \
  "$output/candidate/recovery_vendor.img"
```

The outputs are full-partition `candidate/recovery_ramdisk.img`, `candidate/recovery_vendor.img` and `candidate/recovery-build.json`. Policy generation and packaging preserve the audited factory-policy hash check, recovery-only permissive policy, scoped kernel loop access and native init-log permissions, crypto fingerprint/size/SHA-256 checks, ARM64 ELF linkage checks, static BusyBox checks, AVB verification and partition-capacity checks. The final ramdisk policy hash is verified after packing. Preserve the input files, resolved source manifest, tool versions and generated reports alongside the artifacts for subsequent rebuilds.

#### Check the host entry points

```bash
python3 -B "$device_tree/tools/prepare_recovery.py" --help
python3 -B "$device_tree/tools/patch_recovery_policy.py" --help
python3 -B "$device_tree/tools/check_orangefox_release.py" --help
python3 -B -m unittest discover -s "$device_tree/tools" -p test_recovery_paths.py -v
bash -n "$device_tree/tools/build_recovery.sh"
bash -n "$device_tree/tools/sync_orangefox.sh"
```

The path regression executes the sync/build entry scripts in temporary source trees with network, patch application and Android compilation replaced by fixtures. It exercises integrated, standalone, in-source and symlink paths, repeated runs, Git metadata preservation, both manifest sources and the isolated Python import closure.

To apply the input, display and CLI subset to an existing source tree, run the following command from the synchronized source root.

```bash
bash device/huawei/cetus/recovery/apply-input-display-patch.sh
```

The optional `SOURCE_DIR` argument selects the Android/OrangeFox source root containing `bootable/recovery`. With no argument, the script derives that root from its `device/huawei/cetus/recovery/` location. For a separately checked-out device tree, use `bash /path/to/android_device_huawei_cetus/recovery/apply-input-display-patch.sh /path/to/source`. The script checks and applies each of the eleven files separately, verifies already-applied changes with a reverse check, and stops on a conflict.

`recovery/patches/input-display.patch` targets OrangeFox core `a120c3f76faa1f436acb52aa51467e7dfba0a236`. It combines five minuitwrp file diffs from `mate50-port/tools/patches/orangefox-recovery-storage.patch`, the `twrp-functions.cpp` diff from `mate50-port/tools/patches/orangefox-recovery-brightness.patch` and five CLI file diffs from `mate50-port/tools/patches/orangefox-recovery-cli.patch`. The CLI diffs cover `gui/gui.cpp`, `gui/action.cpp`, `gui/objects.hpp`, `openrecoveryscript.cpp` and `openrecoveryscript.hpp`. The patch handles Huawei THP/input_mt_wrapper Protocol-A input, filters empty frames, protects blanked DRM presentation and bounds brightness writes to the configured panel maximum. Fresh application, repeated application and a partially patched tree passed the publication-entry regression.

For GUI-driven CLI requests, completion is deferred until `twcmd` finishes `operation_end`, the entire action batch completes and the worker is marked idle. The worker posts a pending notification. The GUI thread owns FIFO response closure and listener recreation, restoring the listener before publishing response EOF. Busy rejection clears `orsout` and restores the listener. Direct `Run_CLI_Command` callers retain synchronous completion unless explicitly deferred. The CLI source regressions passed all 24 tests, and the brightness/publication suite passed all five tests. On December 25, the installed update passed 40 immediate consecutive requests, a two-second operation followed immediately by another request, and mixed direct and threaded requests. The five CLI files retain their GPL-3.0-or-later terms and TeamWin/OrangeFox attribution. [Licensing details](NOTICE.md)

The OrangeFox R12.1 status-bar, CLI, brightness and torch update booted on December 25, 2026. Its recovery_ramdisk is 41,943,040 bytes with SHA-256 `4b34ea1c37a0168931947c71f83b4d68ed56aa07d6dcbc6e24dbcf6ce44bfe89`, verified by full-partition readback. Brightness uses maximum 4095 and GUI and init defaults of 2048. A saved value of 10000 passed wake-up clamping. The captured PM8350C torch driver and both control nodes are integrated among 170 selected modules. This boot passed an 84-sample, 40-level slider sweep, three torch hotkey cycles, two toolbar cycles, 120 one-second screen-off samples, three wake cycles and 20 hardware-diagnostic iterations. Early tracing confirmed that the retained MSM module frees a registered fb_info. Recovery disables legacy fbdev emulation through the recovery SELinux domain before module loading and renders through DRM. The booted parameter is N and the stale fb0 node is absent. Periodic diagnostics enumerate framebuffer directories. The baseline WSL regression run passed all 187 tests across layout, CLI, brightness, packaging, APEX and relinking. Shared-kernel lifecycle source repair, physical flicker observation and actual flashlight illumination remain pending. Boot logs are saved under `/log/twrp/<boot_id>/`.

Status-bar verification on December 25, 2026 at 23:16
The December 25 OrangeFox R12.1 `recovery_ramdisk` was read back from the full partition and matches the installed image. Its SHA-256 is `301b7e6b65bffb29d8c0c8bca992108649360c76046eb56151ce85f46714748a`, and the boot ID is `25b0a064-9178-4500-aa08-1009e670bd27`. The captured panel is 1224 × 2700 with a 1080 × 2382 theme, `OF_STATUS_H=108` and 48 theme pixels of left and right padding. The latest device screenshot places the leftmost clock glyph at x59 and the rightmost battery glyph at x1165, giving 59- and 58-pixel edge clearances. Corner and center-cutout overlap are both zero, and all six layout tests passed. Recovery ADB, battery and CPU thermal checks passed, and automated input-injection checks passed. Human touch, power-key behavior and physical panel alignment remain for on-device observation. The corrected layout is present in the integration tree, publication tree and actual build tree. The recorded ADB endpoint was specific to that session. Reconfirm the correct device and port before any diagnostics. A USB connection or a single “Full” reading does not establish adequate charging.

The status-bar layout uses the captured 1224 × 2700 panel geometry, a 122-pixel factory top inset and 98-pixel rounded corners. `OF_STATUS_H=108` maps to 122.4 physical pixels in the 1080-wide portrait theme. Both status indents use 48 theme pixels. In boot `25b0a064-9178-4500-aa08-1009e670bd27`, the clock and battery glyphs have 59- and 58-pixel edge clearances, corner and center-cutout overlap are zero, and all six layout tests passed. The synchronized configuration is present in the integration, publication and actual build trees.

#### Earlier validation records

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

本仓库为 Huawei Mate 50 CET-AL00（设备代号 `cetus`，Qualcomm SM8475 / `taro`）提供设备配置，由 Codex 维护，用于独立社区 LineageOS `lineage-24.0` 移植。

### 设备信息

| 项目 | 内容 |
| --- | --- |
| 型号 | Huawei Mate 50 CET-AL00 |
| 设备代号 / 平台 | `cetus` / `taro` |
| 处理器 | Qualcomm SM8475 |
| 原厂基线 | HarmonyOS 4.0.0.128(C00E116)，Android 12 vendor，API 31 |
| 内核基线 | Huawei Linux 5.10.136 |
| 显示配置 | 1224 × 2700，密度 520 |
| Recovery 目标 | OrangeFox R12.1 community / Unofficial（社区非官方版），`recovery_ramdisk` |

### 移植状态

| 组件 | 当前进展 |
| --- | --- |
| LineageOS 24 | 正在编译 `systemimage`，完整构建及最终 `system.img` 搭配两版内核的实机验收仍待完成 |
| Vendor 兼容 | 沿用原厂 API 31 vendor，由 vendor 仓库打包 VNDK 31 运行库 |
| 指纹 / 人脸 | 已包含框架桥接与覆盖配置，等待 LineageOS 实机验证 |
| 内核 | 两版均包含 F2FS 只读配额修复，2026 年 12 月 25 日进入原厂 Android 12，各通过全部 431 个原厂模块 ABI 检查并加载 398 个模块。BakaSU ADB root 与管理器状态已验证 |
| OrangeFox | 12 月 25 日已安装 R12.1 状态栏、CLI、亮度与手电筒更新。自动布局、注入触摸与按键输入、CLI 及稳定性检查通过。屏幕贴合与灯光的现场确认、人工触控和按键、凭据解锁及最终 LineageOS 24 组合仍待验收 |

仓库上传安排在 LineageOS 24 完整构建及两版内核的实机验收完成之后。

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
bash device/huawei/cetus/apply-patches.sh || exit 1
export GOMAXPROCS=2 GOGC=50 GOMEMLIMIT=32GiB GOEXPERIMENT=nosynchashtriemap
unset SOONG_ONLY SOONG_PARTIAL_ANALYSIS
source build/envsetup.sh || exit 1
lunch lineage_cetus-trunk_staging-userdebug || exit 1
[ "$(get_build_var PRODUCT_SHIPPING_API_LEVEL)" = 31 ] || exit 1
m systemimage -j2
```

此例在同一输出树使用两个并行任务，需预留足够内存和交换空间。不要在该树重复启动构建。输出为 `out/target/product/cetus/system.img`。补丁基线与许可记录在 [NOTICE.md](NOTICE.md) 中。再次运行补丁脚本时，会校验已经应用的修改。

框架覆盖层包含原厂物理像素开孔路径 `M-36,122l72,0l0,-122l-72,0z` 和已采集的 `rounded_corner_radius=98px`。在 1224 × 2700 面板上，该路径对应顶部中央 x576–648、y0–122 的边界。这些资源加入现有面向 Android 框架的 `CetusBiometricsOverlay`。本地 AAPT2 预编译工具已通过资源编译、链接及编译值检查。镜像导出校验会提取已安装 APK，核对编译后的开孔、圆角与生物识别资源值。已使用已编译 APK、debugfs 和 Lineage 源码 AAPT2，在两种受支持布局的小型 ext4 测试镜像中跑通提取与资源检查。最终镜像收录、运行时覆盖层激活和 LineageOS 屏幕对齐等待构建与实机启动验证。

`system/core` 补丁导入原厂 `/vendor/ueventd.rc`，读取 API 31 vendor 提供的设备节点权限与附加固件搜索目录。实机只读检查已确认该旧版路径。冷启动后的节点权限与 HAL 启动情况等待最终 LineageOS 镜像验证。

### Recovery 集成

`recovery/orangefox-release.json` 固定 OrangeFox R12.1 的 recovery 与 vendor 提交。Recovery 配置沿用设备独立的内核和 DTB 布局，目标分区为 `recovery_ramdisk`。硬件启动脚本负责加载匹配的原厂模块，初始化触摸、USB、电源与温度节点，并将启动日志保存到 `/log/twrp/<boot_id>/`。

唯一 Recovery 目标是 **OrangeFox R12.1**。`twrp_cetus-eng` 与 `twrp` 命令是平台兼容接口。通用 `recovery.img` 仅是分离式封装输入，不能直接刷入。原厂 FBE 未验证，保持 `/data` 锁定。只从确认正常进入、显示触控和硬件均可用的 OrangeFox 重启回 Android。

新增的电量显示补丁同时读取 `battery`、`battery_gauge` 和 `bk_battery`，取三者最低值；容量不完整时显示 `--%`。仅 USB 在线且两个状态均为 `Charging` 才显示充电。此改动只修正读数，不调节充电电流，也不能证明供电稳定。低于 50%、读数异常或供电不稳定时不刷写。

#### 从本设备树构建 (OrangeFox R12.1)

`tools/` 中的主机工具复用集成项目 `mate50-port/tools` 的实现。主机需满足 Android 12.1 编译依赖，并具备 Python 3.10 或更新版本、Bash、Git、repo、rsync、patch 和 lz4。在独立检出的设备树根目录运行，例如 `/absolute/path/android_device_huawei_cetus`，并替换下面的绝对源码路径。

```bash
device_tree="$(pwd -P)"
source_dir=/absolute/path/orangefox-r12.1
bash "$device_tree/tools/sync_orangefox.sh" "$source_dir" 4
bash "$device_tree/tools/build_recovery.sh" "$source_dir" 1
python3 -B "$device_tree/tools/check_orangefox_release.py" "$source_dir" \
  --release-config "$device_tree/recovery/orangefox-release.json" \
  --device-config "$device_tree/recovery/orangefox.mk"
```

设备树已检出到 OrangeFox 源码内的 `device/huawei/cetus` 时，从 OrangeFox 源码根目录运行。

```bash
device_tree="$(realpath device/huawei/cetus)"
source_dir="$(pwd -P)"
bash "$device_tree/tools/build_recovery.sh" "$source_dir" 1
```

产品为 `twrp_cetus-eng`，编译产物为 `$source_dir/out/target/product/cetus/recovery.img`。构建入口按顺序应用 init、策略、Recovery 运行时、输入、显示、CLI、APEX、F2FS 和打包补丁，并进行正向与反向检查。设备文件同步到 `device/huawei/cetus`。源目录与目标目录相同时跳过同步，符号链接指向同一目录时同样适用，rsync 排除 Git 元数据。

`tools/manifests/cetus-orangefox.xml` 固定 R12.1 core、vendor 及已测试的 `system/core`、`system/vold`、`external/f2fs-tools`、`build/make` 和 `vendor/twrp` 提交。主题使用固定 core 记录的 gitlink。同步从 `twrp-12.1` 平台清单开始，完整解析后的固定清单输出到 `$source_dir/.repo/mate50-orangefox-pinned.xml`。保存该文件、本地输入和产物报告，以复现其余平台项目的具体提交。集成目录布局继续使用脚本内嵌的同一份本地清单。

#### 本地封装输入

将以下输入保存在本检出目录之外的本地目录。示例沿用既有 Recovery 工作流的原厂 `4.0.0.128` 基线。

| 本地路径 | 所需内容 |
| --- | --- |
| `capture/images/` | 原厂整分区 `recovery_ramdisk.img`、`recovery_vendor.img` 与 `vendor_boot.img`，工具从镜像读取原厂内核模块及依赖元数据 |
| `capture/properties.json`、`capture/vendor-configs.tar` | 配套原厂属性、触控固件和 crypto HAL 配置 |
| `factory.sepolicy` | 从同一原厂 `recovery_vendor.img` 提取的已审计策略，预期 SHA-256 为 `f1d91da266d142e655202d1f1cc570489fae111006fcdf51ff251b3130660175` |
| `factory-runtime/` | 已有 crypto 快照，含 `dependencies.json` 及按原始 system/vendor 路径保存的文件 |
| `touch-dependencies/` | 完整的本地 ARM64 共享库依赖缓存，使用 `system/lib64`、`vendor/lib64` 和 `system/lib64/bootstrap` 路径 |
| `runtime-busybox` | 用户提供的静态 ARM64 BusyBox，含 sh、tar、XZ、sha256sum、cp、rm 和 mkdir applet |
| `adbkey.pub` | 主机 ADB 公钥的一行内容 |
| `source_dir` 内的主机工具 | 所选 Android 源码的 `out/host/linux-x86/bin/sepolicy-analyze` 和 `external/avb/avbtool.py` |

依赖缓存提供共享库。上述两个含模块的采集镜像提供本地原厂模块快照及依赖元数据。私钥、原厂镜像、快照、模块及库缓存、BusyBox 二进制和采集日志均保存在本地输入或证据目录。发布工具包含作为 Python 导入依赖的 `collect_device.py` 与 `collect_recovery_crypto.py`。下面的封装命令从本地输入解析依赖，缓存缺失时封装报错。

沿用任一构建示例中的 `device_tree` 和 `source_dir`，将 `inputs` 与 `output` 替换为本地绝对路径。输出目录须位于 capture 目录之外。

```bash
set -euo pipefail
inputs=/absolute/path/cetus-local-inputs
output=/absolute/path/cetus-recovery-output
mkdir -p "$output/repack-tmp"
export TMPDIR="$output/repack-tmp"
export PYTHONDONTWRITEBYTECODE=1
python3 -B "$device_tree/tools/check_orangefox_release.py" "$source_dir" \
  --release-config "$device_tree/recovery/orangefox-release.json" \
  --device-config "$device_tree/recovery/orangefox.mk" \
  > "$output/release-check.json"
python3 -B "$device_tree/tools/patch_recovery_policy.py" \
  --factory-policy "$inputs/factory.sepolicy" \
  --analyzer "$source_dir/out/host/linux-x86/bin/sepolicy-analyze" \
  --output "$output/recovery.sepolicy" \
  > "$output/policy-generation.json"
python3 -B "$device_tree/tools/prepare_recovery.py" \
  --capture "$inputs/capture" \
  --orangefox-image "$source_dir/out/target/product/cetus/recovery.img" \
  --stock-permissive-policy "$output/recovery.sepolicy" \
  --sepolicy-analyze "$source_dir/out/host/linux-x86/bin/sepolicy-analyze" \
  --dependency-cache "$inputs/touch-dependencies" \
  --crypto-dependencies "$inputs/factory-runtime" \
  --runtime-busybox "$inputs/runtime-busybox" \
  --adb-key "$inputs/adbkey.pub" \
  --avbtool "$source_dir/external/avb/avbtool.py" \
  --output "$output/candidate"
sha256sum "$output/candidate/recovery_ramdisk.img" \
  "$output/candidate/recovery_vendor.img"
```

输出为整分区 `candidate/recovery_ramdisk.img`、`candidate/recovery_vendor.img` 和 `candidate/recovery-build.json`。策略生成与封装保留原厂策略哈希检查、仅 recovery 域 permissive、限定的 kernel loop 访问和原生 init 日志权限，以及 crypto fingerprint、大小和 SHA-256 检查、ARM64 ELF 链接闭包、静态 BusyBox、AVB 与分区容量校验。封装后再次核对最终 ramdisk 内策略哈希。后续重建需一并保存输入文件、完整固定清单、工具版本和生成报告。

#### 检查主机入口

```bash
python3 -B "$device_tree/tools/prepare_recovery.py" --help
python3 -B "$device_tree/tools/patch_recovery_policy.py" --help
python3 -B "$device_tree/tools/check_orangefox_release.py" --help
python3 -B -m unittest discover -s "$device_tree/tools" -p test_recovery_paths.py -v
bash -n "$device_tree/tools/build_recovery.sh"
bash -n "$device_tree/tools/sync_orangefox.sh"
```

路径回归在临时源码目录中执行同步和构建入口，以测试夹具替代联网、源码补丁应用及 Android 编译。覆盖集成布局、独立检出、源码内检出、符号链接路径、重复执行、Git 元数据保留、两种清单来源及隔离的 Python 导入闭包。

在既有源码树上单独应用输入、显示与 CLI 补丁时，从已同步的源码根目录运行下面的入口。

```bash
bash device/huawei/cetus/recovery/apply-input-display-patch.sh
```

可选参数 `SOURCE_DIR` 指定包含 `bootable/recovery` 的 Android/OrangeFox 源码根目录。省略参数时，脚本从自身所在的 `device/huawei/cetus/recovery/` 路径推导根目录。设备树独立检出时可执行 `bash /path/to/android_device_huawei_cetus/recovery/apply-input-display-patch.sh /path/to/source`。脚本逐个检查并应用十一个文件，对已应用内容执行反向检查，遇到冲突立即停止。

`recovery/patches/input-display.patch` 面向 OrangeFox core `a120c3f76faa1f436acb52aa51467e7dfba0a236`，合并本地 `mate50-port/tools/patches/orangefox-recovery-storage.patch` 的五个 minuitwrp 文件差异、`mate50-port/tools/patches/orangefox-recovery-brightness.patch` 中的 `twrp-functions.cpp` 差异，以及 `mate50-port/tools/patches/orangefox-recovery-cli.patch` 的五个 CLI 文件差异。CLI 差异涉及 `gui/gui.cpp`、`gui/action.cpp`、`gui/objects.hpp`、`openrecoveryscript.cpp` 和 `openrecoveryscript.hpp`。补丁处理 Huawei THP/input_mt_wrapper 的 Protocol-A 输入，过滤空帧，保护 blank 期间的 DRM 提交，并按配置的面板上限限制亮度写入。发布入口的首次应用、重复应用和部分已应用工作区回归均已通过。

GUI 驱动的 CLI 请求会延迟完成通知，直至 `twcmd` 完成 `operation_end`、整个 action 批次结束且工作线程状态已置为空闲。工作线程提交待处理通知，由 GUI 线程负责关闭 FIFO 响应和重建监听，并在发布响应 EOF 前恢复监听。忙碌拒绝路径会清空 `orsout` 并恢复监听。直接调用 `Run_CLI_Command` 时，默认保持同步完成通知，显式要求时可延迟。CLI 源码回归 24 项及亮度／发布回归 5 项均已通过。12 月 25 日安装的更新已通过 40 次连续请求、两秒操作后立即发起下一请求，以及直接与线程请求混合序列的实机验证。五个 CLI 文件沿用 GPL-3.0-or-later 条款及 TeamWin／OrangeFox 署名。[许可详情](NOTICE.md)

OrangeFox R12.1 状态栏、CLI、亮度与手电筒修复基线于 2026-12-25 完成实机启动，该基线 `recovery_ramdisk` 大小为 41,943,040 字节，SHA-256 为 `4b34ea1c37a0168931947c71f83b4d68ed56aa07d6dcbc6e24dbcf6ce44bfe89`，已通过整分区读回核对。亮度最大值为 4095，界面和 init 默认值均为 2048，旧保存值 10000 的唤醒限幅测试通过。PM8350C 手电筒驱动及两个控制节点已接入 170 个选取模块。本轮实机通过 84 点、40 档亮度滑块采样，3 轮手电筒快捷键、2 轮菜单按钮开关、120 次一秒间隔熄屏采样、3 轮唤醒和 20 轮硬件诊断。早期跟踪确认原厂 MSM 模块释放了仍注册的 fb_info。Recovery 在模块加载前通过 recovery 域关闭 legacy fbdev 仿真，界面使用 DRM，重启后参数为 N，失效 fb0 节点消失。周期诊断只枚举 framebuffer 目录。本轮 WSL 回归覆盖布局、CLI、亮度、打包、APEX 与重链接，187 项全部通过。共享内核生命周期源码修复、肉眼闪屏与实际灯光表现继续等待验收。启动日志保存在 `/log/twrp/<boot_id>/`。

2026-12-25 23:16 状态栏实机复核（历史记录）
12 月 25 日的 OrangeFox R12.1 `recovery_ramdisk` 已整分区回读并与安装镜像一致，SHA-256 为 `301b7e6b65bffb29d8c0c8bca992108649360c76046eb56151ce85f46714748a`，启动标识为 `25b0a064-9178-4500-aa08-1009e670bd27`。面板几何为 1224 × 2700，主题为 1080 × 2382，`OF_STATUS_H=108`，左右缩进均为 48 个主题像素。最新设备截图中，时钟字形最左 x59，电量字形最右 x1165，左右净距为 59 与 58 个物理像素，圆角和中央开孔重叠均为 0，6 项布局测试全部通过。Recovery 的 ADB、电量和 CPU 温度检查通过，自动输入注入检查也通过。人工触控、电源键和实体屏幕贴合仍待现场观察。状态栏偏移修复已写入集成设备树、发布设备树和实际构建树。该次 ADB 端口仅作历史记录。诊断前重新核实目标设备与端口。USB 在线或单路显示 Full 不能证明供电可靠。

状态栏采用已采集的 1224 × 2700 面板、122 像素原厂顶部安全区和 98 像素圆角参数。1080 宽纵向主题中，`OF_STATUS_H=108` 对应 122.4 个物理像素，左右边距均为 48 个主题像素。启动 `25b0a064-9178-4500-aa08-1009e670bd27` 的截图中，时钟与电量距屏幕左右边缘分别为 59、58 个物理像素，圆角和中央开孔重叠均为 0，6 项布局测试全部通过。集成设备树、发布设备树和实际构建树已同步。

#### 历史验证记录

2026 年 12 月 18 日刷入的 R12.1 ramdisk 的 SHA-256 为 `83926e3f5a56ba73114b559ee81fa82b83da7fbdd7a1d68ef194c4634402ef79`，已通过整分区读回核对。软件 evdev 屏幕回归（`sendevent`）记录了连续 180 秒亮度为 `0`，忽略 20 组空 Protocol-A 帧，并完成三轮注入电源键唤醒。2026 年 12 月 18 日另一次五分钟实时只读熄屏采样中，60 次背光亮度读数均为 `0`。21:31:16 至 21:41:27 +08:00 完成第二次 10 分钟纯被动熄屏监测，600 次一秒样本均保持亮度设定 `0`、DRM DPMS Off 和 connector disabled，输入日志未记录按键或触摸事件。用户反馈的自行亮屏本轮未复现，证据位于 `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/passive-wake-20261218-213116-227771/`。另一次 120 秒启动观察通过，Recovery PID 稳定，USB 为 `configured`，电池读数为 `100`，温度可读，加密服务运行正常。屏幕超时已恢复为 60 秒。证据保存在本仓库之外的本地集成工作区路径 `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/listeners-after-reboot/`、`mate50-port/out/verification/orangefox-listeners-live-20261218/` 与 `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/live-readonly-20261218/`。人工触摸与实体电源键验证仍待完成。
第三次 10 分钟纯被动采样于 22:15:18 至 22:25:29 +08:00 进行。600 个一秒样本均保持亮度设定 `0`、DRM DPMS Off 和 connector disabled，输入日志没有按键或触摸事件。报告保存在 `mate50-port/out/verification/orangefox-screen-wake-extended-20261218/passive-wake-long-20261218-221518/`。

20:18:25 开始的诊断采样在设备 uptime 12870.867 与 12871.040 记录到 `/dev/input/event1` 的 `KEY_POWER` down/up，事件发生时亮度设定为 `0`，随后 uptime 12872.002 出现触摸 ABS 数据。现有记录无法确定该电源键事件来自人工操作还是设备上报。

原厂 data 解密仍待完成。独立限时 `Decrypt_DE` 探针已访问 KeyMint 并返回 `-33`。探测后已核验现有加密 DE 密钥文件和 Recovery 诊断 marker。

第一次刷入后的启动曾异常返回 Android，原因仍待定位，尚未取得 panic 栈。Recovery 集成继续使用上述原厂 Android vendor 基线。

### 来源与许可

本项目自行编写且标记为 Apache-2.0 的配置与支持代码采用 [LICENSE](LICENSE)。平台补丁继续适用目标文件的原有许可。F2FS 补丁涉及 GPLv2 代码，其部分文件的 LGPL 双重许可按随附 COPYING 文件记录。原厂提取组件保留原始权利与声明。[NOTICE.md](NOTICE.md) 列出实际使用的上游提交、组件许可及研究参考。

设备规格表与构建章节参考同类 LineageOS 设备仓库的文档结构。README 排版参考为 [LineageOS/android_device_xiaomi_cupid](https://github.com/LineageOS/android_device_xiaomi_cupid)。
