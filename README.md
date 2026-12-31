# Huawei Mate 50 (cetus)

Device configuration for the Huawei Mate 50 CET-AL00, maintained by Codex for an independent LineageOS 24 bring-up.

## Device information

| Item | Details |
| --- | --- |
| Model | Huawei Mate 50 CET-AL00 |
| Device | `cetus` |
| Platform | Qualcomm SM8475 (`taro`) |
| Vendor baseline | Android 12, API 31 |
| Kernel baseline | Linux 5.10.136 |
| Display | 1224 × 2700 |

This is an unofficial community port. Device support and installation remain under development.

## Build

Initialize and sync the LineageOS source tree with the `mate50.xml` local manifest. From the source root, apply the device compatibility patches and build the system image.

```bash
bash device/huawei/cetus/apply-patches.sh
source build/envsetup.sh
lunch lineage_cetus-trunk_staging-userdebug
m systemimage
```

## Related projects

- `mate50-lineageos24-manifest` — source synchronization for the device, vendor files, and kernel support.
- `android_vendor_huawei_cetus` — factory compatibility files for `vendor/huawei/cetus`.
- `android_kernel_huawei_cetus` — build configuration and tools for the Huawei kernel source.

## Source tree

- `lineage_cetus.mk`, `device.mk`, and `BoardConfig.mk` define the product and board.
- `overlay/` and `sepolicy/` contain device-specific framework and policy configuration.
- `proprietary-files.txt` and `extract-files.py` define vendor file integration.
- `recovery/` and `twrp_cetus.mk` provide the OrangeFox recovery configuration.
- `patches/` and `apply-patches.sh` contain platform compatibility changes.

## Recovery

The recovery configuration targets OrangeFox R12.1 community / Unofficial and the device's `recovery_ramdisk` partition. Recovery build support is maintained in this device tree.

## License

See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md) for licensing and attribution information.

---

# 华为 Mate 50（cetus）

本仓库为华为 Mate 50 CET-AL00 提供设备配置，由 Codex 维护，用于独立社区 LineageOS 24 移植。

## 设备信息

| 项目 | 内容 |
| --- | --- |
| 型号 | Huawei Mate 50 CET-AL00 |
| 设备代号 | `cetus` |
| 平台 | Qualcomm SM8475（`taro`） |
| Vendor 基线 | Android 12，API 31 |
| 内核基线 | Linux 5.10.136 |
| 屏幕 | 1224 × 2700 |

这是非官方社区移植项目，设备支持与安装流程仍在开发中。

## 编译

使用 `mate50.xml` 本地清单 初始化并同步 LineageOS 源码。在源码根目录应用设备兼容补丁并编译系统镜像。

```bash
bash device/huawei/cetus/apply-patches.sh
source build/envsetup.sh
lunch lineage_cetus-trunk_staging-userdebug
m systemimage
```

## 相关项目

- `mate50-lineageos24-manifest`：同步设备树、vendor 文件与内核构建支持。
- `android_vendor_huawei_cetus`：提供 `vendor/huawei/cetus` 所需的原厂兼容文件。
- `android_kernel_huawei_cetus`：提供华为内核源码的构建配置与工具。

## 源码结构

- `lineage_cetus.mk`、`device.mk` 与 `BoardConfig.mk` 定义产品和主板配置。
- `overlay/` 与 `sepolicy/` 保存设备专用框架和策略配置。
- `proprietary-files.txt` 与 `extract-files.py` 定义 vendor 文件集成方式。
- `recovery/` 与 `twrp_cetus.mk` 提供 OrangeFox recovery 配置。
- `patches/` 与 `apply-patches.sh` 包含平台兼容修改。

## Recovery

Recovery 配置面向 OrangeFox R12.1 community / Unofficial，并使用设备的 `recovery_ramdisk` 分区。本设备树提供相应的 recovery 构建支持。

## 许可

许可与归属信息见 [LICENSE](LICENSE) 和 [NOTICE.md](NOTICE.md)。
