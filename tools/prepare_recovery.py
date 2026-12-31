#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Package OrangeFox and the Huawei Cetus split recovery hardware dependencies."""
import argparse
from collections import deque
import hashlib
import io
import json
import lzma
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import stat
import struct
import tarfile
import xml.etree.ElementTree as ET

from avb_image import add_hash_footer
from boot_image import BootImage, PARTITION_SIZES, vendor_ramdisk
from collect_device import remote
from collect_recovery_crypto import CRYPTO_ROOTS, CRYPTO_SERVICES, LIBRARY_DIRECTORIES as CRYPTO_LIBRARY_DIRECTORIES
from cpio_archive import Entry, compress, compression_format, decompress, entries, write
from elf_file import ElfFile
from recovery_linker import validate_recovery_linkage
import patch_recovery_policy as recovery_policy

TOUCH_LIBRARIES = (
    "libaftouch.so", "libthp.so", "libthp_v3.so", "libthpinterface.so",
    "libthplog.so", "libthpsys.so",
)
LIBRARY_DIRECTORIES = ("system/lib64", "vendor/lib64", "system/lib64/bootstrap")

RECOVERY_VENDOR_SUPPORT_FILES = frozenset({
    "vendor/bin/usb_port",
    "vendor/etc/recovery.fstab",
    "vendor/ueventd.rc",
})
RECOVERY_VENDOR_CONFLICTING_INIT_FILES = {
    "vendor/etc/init/usb_port.rc":
        "Legacy USB property bridge can override OrangeFox ConfigFS ADB selection",
    "vendor/etc/init/init.recovery.huawei.rc":
        "Conflicts with OrangeFox recovery initialization on the split-recovery device",
    "vendor/etc/init/init.recovery.taro_64.rc":
        "Starts factory-only module, modem, WLAN, and vendor-manager services",
    "vendor/etc/init/aptouch_daemon.rc":
        "OrangeFox starts the captured Cetus touch daemon from its recovery ramdisk",
}


EARLY_RECOVERY_MODULES = (
    "i2c-msm-geni.ko", "repeater-i2c-eusb2.ko", "spi-msm-geni.ko",
    "phy-msm-snps-eusb2.ko", "phy-msm-snps-hs.ko",
    "phy-msm-ssusb-qmp.ko", "nb7vpq904m.ko", "dwc3-msm.ko", "msm_drm.ko", "thp.ko",
    "goodix_thp.ko", "focaltech_thp.ko", "synaptics_thp.ko",
    "novatek_thp.ko", "qseecom-mod.ko",
    "qcom-spmi-pmic.ko", "pinctrl-spmi-gpio.ko",
    "pm8941-pwrkey.ko", "qcom-pon.ko",
    "qcom-vadc-common.ko", "qcom-spmi-adc5.ko", "qti-adc-tm.ko",
    "qcom-spmi-temp-alarm.ko", "qti_battery_charger_main.ko",
    # The PM8350C torch driver provides OrangeFox LED brightness controls.
    "leds-qti-flash.ko",
    # The ADSP SMP2P supplier must be present before the remoteproc and
    # loader drivers can bind. Its dependency closure is resolved from the
    # captured modules.dep and ELF modinfo metadata.
    "smp2p.ko",
    # The factory battery and PMIC GLINK path depends on the ADSP PAS
    # remoteproc chain. Keep it available for battery and thermal providers
    # that defer their probe until the power subsystem is online.
    "qcom_q6v5_pas.ko",
    "q6_pdr_dlkm.ko", "q6_notifier_dlkm.ko", "snd_event_dlkm.ko",
    "adsp_loader_dlkm.ko", "spf_core_dlkm.ko", "gpr_dlkm.ko",
    "qti_battery_debug.ko", "power_glink_module.ko",
    "charger-ulog-glink.ko", "power_glink_ulog.ko", "power_gpio_misc.ko",
    "power_panel_event.ko", "power_extra_event.ko", "thermal_pause.ko",
)


def device_recovery_root():
    """Locate recovery overlays beside tools or in the integrated project layout."""
    project_root = Path(__file__).resolve().parents[1]
    standalone_root = project_root / "recovery/root"
    if standalone_root.is_dir():
        return standalone_root
    integrated_root = project_root / "device/huawei/cetus/recovery/root"
    if not integrated_root.is_dir():
        raise FileNotFoundError(f"Cetus recovery overlays are missing under {project_root}")
    return integrated_root


def collect_early_modules(capture):
    image_data = (capture / "images/vendor_boot.img").read_bytes()
    vendor_image_data = (capture / "images/recovery_vendor.img").read_bytes()
    ramdisk, _, _ = vendor_ramdisk(image_data)
    factory = {entry.name: entry for entry in entries(decompress(ramdisk))}
    recovery_vendor = BootImage.parse(vendor_image_data)
    vendor_files = {entry.name: entry for entry in entries(decompress(recovery_vendor.ramdisk))}
    module_directory = "lib/modules/"
    inventories = (("vendor_boot", factory, module_directory),
                   ("recovery_vendor", vendor_files, "vendor/lib/modules/"))
    modules = {}
    origins = {}
    hard_dependencies = {}
    metadata_dependencies = {}
    soft_dependencies = {}
    soft_dependency_lines = []
    source_alias_lines = []
    blocklist_lines = []
    for image_name, source_files, directory in inventories:
        for path, entry in source_files.items():
            if not path.startswith(directory) or not path.endswith(".ko") or not entry.is_file:
                continue
            destination = module_directory + PurePosixPath(path).name
            if destination in modules and modules[destination].data != entry.data:
                raise ValueError(f"Conflicting factory modules at {destination}")
            modules[destination] = Entry(destination, entry.mode, entry.uid, entry.gid, entry.data)
            origins[destination] = f"{image_name}:{path}"
            fields = ElfFile(entry.data).section_data(".modinfo").split(b"\0")
            dependencies = [field.split(b"=", 1)[1].decode() for field in fields
                            if field.startswith(b"depends=")]
            metadata_dependencies[destination] = [name.replace("-", "_")
                                                  for value in dependencies
                                                  for name in value.split(",") if name]
        for line in source_files[directory + "modules.dep"].data.decode().splitlines():
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            module, dependencies = line.split(":", 1)
            destination = module_directory + PurePosixPath(module).name
            hard_dependencies[destination] = [PurePosixPath(path).stem.replace("-", "_")
                                              for path in dependencies.split()]
        for line in source_files[directory + "modules.softdep"].data.decode().splitlines():
            fields = line.split("#", 1)[0].split()
            if not fields:
                continue
            if len(fields) < 4 or fields[0] != "softdep" or fields[2] not in ("pre:", "post:"):
                raise ValueError(f"Unexpected factory soft dependency: {line}")
            module = fields[1].replace("-", "_")
            soft_dependencies.setdefault(module, []).extend(
                name.replace("-", "_") for name in fields[2:] if name not in ("pre:", "post:"))
            soft_dependency_lines.append(line)
        for name, lines in (("modules.alias", source_alias_lines),
                            ("modules.blocklist", blocklist_lines)):
            entry = source_files.get(directory + name)
            if entry:
                lines.extend(entry.data.decode().splitlines())
    canonical_names = {PurePosixPath(path).stem.replace("-", "_"): path for path in modules}
    if len(canonical_names) != len(modules):
        raise ValueError("Factory modules have conflicting canonical names")
    factory_boot_modules = [name.strip() for name in
                            factory[module_directory + "modules.load"].data.decode().splitlines()
                            if name.strip() and not name.lstrip().startswith("#")]
    roots = list(dict.fromkeys(factory_boot_modules
                               + list(EARLY_RECOVERY_MODULES)))
    # Load the I2C-backed eUSB2 repeater before PHYs and the DWC3 glue driver.
    usb_modules = (
        "i2c-msm-geni.ko",
        "repeater-i2c-eusb2.ko",
        "phy-msm-snps-eusb2.ko",
        "phy-msm-snps-hs.ko",
        "phy-msm-ssusb-qmp.ko",
        "nb7vpq904m.ko",
        "dwc3-msm.ko",
    )
    usb_roots = [name for name in usb_modules if name in roots]
    spi_modules = ("spi-msm-geni.ko",)
    spi_roots = [name for name in spi_modules if name in roots]
    spmi_modules = (
        "qcom-spmi-pmic.ko", "pinctrl-spmi-gpio.ko", "pm8941-pwrkey.ko",
        "qcom-pon.ko", "qcom-vadc-common.ko", "qcom-spmi-adc5.ko",
        "qti-adc-tm.ko", "qcom-spmi-temp-alarm.ko",
    )
    spmi_roots = [name for name in spmi_modules if name in roots]
    adsp_roots = [name for name in ("smp2p.ko", "qcom_q6v5_pas.ko") if name in roots]
    priority_roots = usb_roots + spi_roots + spmi_roots + adsp_roots
    roots = priority_roots + [name for name in roots if name not in priority_roots]
    pending = deque(module_directory + name for name in roots)
    selected = set()
    unresolved_soft_dependencies = []
    supplemented_dependencies = []
    resolved_dependencies = {}
    while pending:
        path = pending.popleft()
        if path in selected:
            continue
        if path not in modules or path not in hard_dependencies:
            raise ValueError(f"Factory early module or dependency is missing: {path}")
        selected.add(path)
        declared = hard_dependencies[path]
        dependencies = list(dict.fromkeys(declared + metadata_dependencies[path]))
        resolved_dependencies[path] = []
        for dependency in dependencies:
            if dependency not in canonical_names:
                raise ValueError(f"Factory module {path} is missing hard dependency {dependency}")
            dependency_path = canonical_names[dependency]
            resolved_dependencies[path].append(dependency_path)
            pending.append(dependency_path)
            if dependency not in declared:
                supplemented_dependencies.append({"module": path, "dependency": dependency_path,
                                                   "source": ".modinfo depends="})
        module_name = PurePosixPath(path).stem.replace("-", "_")
        for dependency in soft_dependencies.get(module_name, []):
            if dependency not in canonical_names:
                unresolved_soft_dependencies.append({
                    "module": module_name,
                    "dependency": dependency,
                    "reason": "absent from captured factory vendor_boot and recovery_vendor modules",
                })
                continue
            pending.append(canonical_names[dependency])
    output = {path: modules[path] for path in sorted(selected)}
    alias_path = module_directory + "modules.alias"
    retained_alias_lines = []
    rejected_aliases = []
    for line_number, line in enumerate(source_alias_lines, start=1):
        fields = line.split()
        if not fields or line.lstrip().startswith("#"):
            retained_alias_lines.append(line)
        elif len(fields) == 3 and fields[0] == "alias":
            retained_alias_lines.append(line)
        else:
            rejected_aliases.append({"line": line_number, "text": line})
    generated_metadata = {
        "modules.alias": retained_alias_lines,
        "modules.blocklist": list(dict.fromkeys(blocklist_lines)),
        "modules.softdep": list(dict.fromkeys(soft_dependency_lines)),
        "modules.dep": ["/" + path + ":" + "".join(" /" + dependency for dependency
                                                    in resolved_dependencies[path])
                        for path in sorted(selected)],
        # Android first-stage init consumes these two names before ueventd starts.
        # Keep its list at the captured boot baseline. The diagnostic service
        # loads hardware-specific modules after second-stage init is available.
        "modules.load": factory_boot_modules,
        "modules.load.recovery": factory_boot_modules,
        "modules.load.cetus": roots,
    }
    for name, lines in generated_metadata.items():
        path = module_directory + name
        output[path] = Entry(path, stat.S_IFREG | 0o644, 0, 0,
                            ("\n".join(lines) + "\n").encode())
    report = {
        "vendor_boot_sha256": hashlib.sha256(image_data).hexdigest(),
        "recovery_vendor_sha256": hashlib.sha256(vendor_image_data).hexdigest(),
        "load_list": roots,
        "load_file": module_directory + "modules.load.cetus",
        "first_stage_load_files": [module_directory + "modules.load",
                                   module_directory + "modules.load.recovery"],
        "first_stage_load_list": factory_boot_modules,
        "loading_stage": "cetus-module-load during early-init before recovery services",
        "usb_first_modules": usb_roots,
        "spi_first_modules": spi_roots,
        "spmi_first_modules": spmi_roots,
        "module_count": len(selected),
        "module_bytes": sum(len(modules[path].data) for path in selected),
        "module_sha256": {path: hashlib.sha256(modules[path].data).hexdigest() for path in sorted(selected)},
        "module_origins": {path: origins[path] for path in sorted(selected)},
        "module_aliases": {
            "source_line_count": len(source_alias_lines),
            "retained_line_count": len(retained_alias_lines),
            "rejected_entries": rejected_aliases,
        },
        "hard_dependencies": "closed over factory modules.dep and ELF .modinfo depends=",
        "supplemented_hard_dependencies": supplemented_dependencies,
        "soft_dependencies": "available captured factory modules included from both images",
        "unresolved_factory_soft_dependencies": sorted(
            unresolved_soft_dependencies, key=lambda item: (item["module"], item["dependency"])),
        "device_loading": "unverified",
    }
    return output, report

def resolve_file(files, name):
    for _ in range(40):
        entry = files.get(name)
        if entry is None:
            return None
        if entry.is_file:
            return entry
        if not stat.S_ISLNK(entry.mode):
            raise ValueError(f"Expected a file at {name}")
        target = entry.data.decode("utf-8")
        name = posixpath.normpath(posixpath.join(posixpath.dirname(name), target)).lstrip("/")
    raise ValueError(f"Symlink loop resolving {name}")


def collect_crypto_payload(capture, dependency_directory):
    properties = json.loads((capture / "properties.json").read_text(encoding="utf-8"))
    manifest = json.loads((dependency_directory / "dependencies.json").read_text(encoding="utf-8"))
    if manifest["vendor_fingerprint"] != properties["ro.vendor.build.fingerprint"]:
        raise ValueError("Crypto dependency fingerprint differs from the captured firmware")
    if manifest.get("missing"):
        raise ValueError("Crypto dependency capture is incomplete")
    output = {}
    sources = {}
    libraries = set()
    recorded_paths = set()
    dependencies = {}

    def add(destination, data, source, executable=False):
        entry = Entry(destination, stat.S_IFREG | (0o755 if executable else 0o644), 0, 0, data)
        if destination in output and output[destination] != entry:
            raise ValueError(f"Conflicting crypto payload file {destination}")
        output[destination] = entry
        sources[destination] = source

    for item in manifest["files"]:
        name = item["path"]
        path = PurePosixPath(name)
        if not path.is_absolute() or ".." in path.parts or "\\" in name or str(path) != name:
            raise ValueError(f"Unsafe crypto dependency path {name}")
        if name in recorded_paths:
            raise ValueError(f"Duplicate crypto dependency path {name}")
        recorded_paths.add(name)
        source = dependency_directory / name.lstrip("/")
        if not source.resolve().is_relative_to(dependency_directory.resolve()):
            raise ValueError(f"Crypto dependency escapes its capture directory: {name}")
        data = source.read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(f"Crypto dependency content differs from its manifest: {name}")
        elf = ElfFile(data)
        if elf.bits != 64 or elf.machine != 183:
            raise ValueError(f"Expected ARM64 crypto ELF at {name}")
        needed = elf.needed_libraries()
        if needed != item["needed"]:
            raise ValueError(f"Crypto dependency edges differ from the ELF at {name}")
        if name == "/system/bin/linker64" or name in CRYPTO_SERVICES:
            destination = f"cetus/crypto/bin/{path.name}"
            executable = True
        elif path.parent == PurePosixPath("/vendor/lib64/hw"):
            destination = str(path).lstrip("/")
            executable = False
            libraries.add(path.name)
        elif str(path.parent) in CRYPTO_LIBRARY_DIRECTORIES:
            destination = f"cetus/crypto/lib64/{path.name}"
            executable = False
            libraries.add(path.name)
        else:
            raise ValueError(f"Unexpected crypto dependency location {name}")
        add(destination, data, f"crypto-capture:{name}", executable)
        dependencies[destination] = needed
    if not set(CRYPTO_ROOTS).issubset(recorded_paths):
        raise ValueError("Crypto capture is missing a required service, linker or HAL module")
    for name, needed in dependencies.items():
        for library in needed:
            if library != "ld-android.so" and library not in libraries:
                raise ValueError(f"Missing crypto dependency {library} required by {name}")

    sku = properties["ro.boot.product.vendor.sku"]
    if PurePosixPath(sku).name != sku or "\\" in sku:
        raise ValueError("Unexpected captured vendor SKU")
    main_manifest = f"vendor/etc/vintf/manifest_{sku}.xml"
    resources = ("vendor/etc/gpfspath_oem_config.xml",
                 "vendor/etc/vintf/manifest/android.hardware.security.keymint-service-qti.xml")
    with tarfile.open(capture / "vendor-configs.tar") as archive:
        for name in resources:
            member = archive.getmember(name)
            if not member.isfile():
                raise ValueError(f"Expected captured crypto resource {name}")
            add(name, archive.extractfile(member).read(), f"vendor-configs.tar:{name}")
        member = archive.getmember(main_manifest)
        if not member.isfile():
            raise ValueError(f"Expected captured HAL manifest {main_manifest}")
        original = ET.fromstring(archive.extractfile(member).read())
        minimal = ET.Element("manifest", original.attrib)
        required = {"android.hardware.gatekeeper", "android.hardware.keymaster"}
        selected = set()
        for hal in original.findall("hal"):
            name = hal.findtext("name")
            if name in required:
                minimal.append(hal)
                selected.add(name)
        if selected != required:
            raise ValueError("Captured vendor manifest lacks required crypto HALs")
        ET.indent(minimal, space="    ")
        add("vendor/etc/vintf/manifest.xml", ET.tostring(minimal, encoding="utf-8") + b"\n",
            f"vendor-configs.tar:{main_manifest}#crypto-hals")
    expected_properties = {name: properties[name] for name in (
        "ro.build.version.release", "ro.build.version.security_patch", "ro.vendor.build.security_patch")}
    report = {"vendor_fingerprint": manifest["vendor_fingerprint"],
              "elf_files": len(manifest["files"]), "dependency_edges": dependencies,
              "required_recovery_properties": expected_properties,
              "orangefox_fbe": "pending", "device_decryption": "pending"}
    return [(entry, sources[name]) for name, entry in sorted(output.items())], report


def collect_stock_recovery_selinux(vendor_image, permissive_policy_path, analyzer=None):
    vendor_files = {entry.name: entry for entry in entries(decompress(vendor_image.ramdisk))}
    stock_policy = vendor_files.get("sepolicy")
    if stock_policy is None or not stock_policy.is_file:
        raise ValueError("Captured recovery_vendor is missing its monolithic sepolicy")

    policy_data = Path(permissive_policy_path).read_bytes()
    policy_audit = recovery_policy.validate_policy_candidate(
        stock_policy.data, policy_data, analyzer)

    contexts = [entry for entry in vendor_files.values()
                if entry.is_file and entry.name.endswith("_contexts")]
    if not contexts:
        raise ValueError("Captured recovery_vendor is missing stock SELinux contexts")

    permissive_policy = Entry("sepolicy", stock_policy.mode, stock_policy.uid,
                              stock_policy.gid, policy_data)
    metadata = {
        **policy_audit,
        "policy_size": len(policy_data),
        "stock_contexts": {
            entry.name: hashlib.sha256(entry.data).hexdigest()
            for entry in sorted(contexts, key=lambda item: item.name)
        },
    }
    return permissive_policy, contexts, metadata


def collect_payload(capture, dependency_cache, adb=None, serial=None, crypto_dependencies=None,
                    stock_permissive_policy=None, sepolicy_analyze=None):
    stock_files = {}
    stock_images = {}
    sources = {}
    for partition in ("recovery_ramdisk", "recovery_vendor"):
        image_path = capture / "images" / f"{partition}.img"
        image_data = image_path.read_bytes()
        image = BootImage.parse(image_data)
        if image.kernel or image.version != 4:
            raise ValueError(f"Unexpected Cetus {partition} layout")
        stock_images[partition] = image
        sources[partition] = hashlib.sha256(image_data).hexdigest()
        for entry in entries(decompress(image.ramdisk)):
            stock_files[entry.name] = entry
    output = {}
    origins = {}
    dependencies = {}
    queue = deque()

    def add_file(destination, entry, origin, executable=False):
        output[destination] = Entry(destination, stat.S_IFREG | (0o755 if executable else 0o644),
                                    0, 0, entry.data)
        origins[destination] = origin
        if entry.data.startswith(b"\x7fELF"):
            elf = ElfFile(entry.data)
            if elf.bits != 64 or elf.machine != 183:
                raise ValueError(f"Expected ARM64 ELF at {origin}")
            needed = elf.needed_libraries()
            dependencies[destination] = needed
            queue.extend(needed)

    def required_file(name):
        entry = resolve_file(stock_files, name)
        if entry is None:
            raise ValueError(f"Captured recovery is missing {name}")
        return entry

    add_file("cetus/bin/linker64", required_file("system/bin/linker64"),
             "recovery_ramdisk:system/bin/linker64", executable=True)
    add_file("cetus/bin/aptouch_daemon", required_file("vendor/bin/aptouch_daemon"),
             "recovery_vendor:vendor/bin/aptouch_daemon", executable=True)
    for library in TOUCH_LIBRARIES:
        path = f"vendor/lib64/{library}"
        add_file(path, required_file(path), f"recovery_vendor:{path}")
    path = "vendor/lib64/thp_project_id_match_rules.xml"
    add_file(path, required_file(path), f"recovery_vendor:{path}")
    firmware_count = 0
    with tarfile.open(capture / "vendor-configs.tar") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if not path.is_relative_to("odm/etc/firmware/ts") or not member.isfile():
                continue
            if ".." in path.parts or "\\" in member.name:
                raise ValueError(f"Unsafe firmware path {member.name}")
            data = archive.extractfile(member).read()
            add_file(str(path), Entry(str(path), stat.S_IFREG | 0o644, 0, 0, data),
                     f"vendor-configs.tar:{member.name}")
            firmware_count += 1
    if not firmware_count:
        raise ValueError("Captured touch firmware directory is empty")

    downloaded = []
    checked_device = False
    processed = set()
    while queue:
        library = queue.popleft()
        # Android's dynamic linker exports the ld-android.so SONAME itself.
        if library == "ld-android.so" or library in processed:
            continue
        if PurePosixPath(library).name != library or "\\" in library:
            raise ValueError(f"Unexpected DT_NEEDED path {library}")
        processed.add(library)
        found = None
        for directory in LIBRARY_DIRECTORIES:
            path = f"{directory}/{library}"
            entry = resolve_file(stock_files, path)
            if entry is not None:
                found = entry, f"captured:{path}"
                break
        if found is None:
            for directory in LIBRARY_DIRECTORIES:
                cached = dependency_cache / directory / library
                if cached.is_file():
                    found = Entry(library, stat.S_IFREG | 0o644, 0, 0, cached.read_bytes()), f"cache:{directory}/{library}"
                    break
        if found is None and serial:
            if not checked_device:
                properties = json.loads((capture / "properties.json").read_text())
                fingerprint = remote(adb, serial, "getprop ro.vendor.build.fingerprint").decode().strip()
                if fingerprint != properties["ro.vendor.build.fingerprint"]:
                    raise ValueError("ADB vendor fingerprint differs from the captured firmware")
                checked_device = True
            for directory in LIBRARY_DIRECTORIES:
                path = f"/{directory}/{library}"
                quoted = shlex.quote(path)
                data = remote(adb, serial, f"if [ -f {quoted} ]; then cat {quoted}; fi", root=True)
                if not data:
                    continue
                ElfFile(data)
                cached = dependency_cache / directory / library
                cached.parent.mkdir(parents=True, exist_ok=True)
                temporary = cached.with_suffix(cached.suffix + ".partial")
                temporary.write_bytes(data)
                temporary.replace(cached)
                downloaded.append(path)
                found = Entry(library, stat.S_IFREG | 0o644, 0, 0, data), f"device:{path}"
                break
        if found is None:
            raise ValueError(f"Missing {library}. Supply --adb and --serial to collect it, or populate --dependency-cache.")
        entry, origin = found
        if not entry.data.startswith(b"\x7fELF"):
            raise ValueError(f"Dependency {origin} is not an ELF library")
        add_file(f"cetus/lib64/{library}", entry, origin)
    recovery_selinux = None
    if stock_permissive_policy:
        policy_entry, context_entries, recovery_selinux = collect_stock_recovery_selinux(
            stock_images["recovery_vendor"], stock_permissive_policy, sepolicy_analyze)
        output[policy_entry.name] = policy_entry
        origins[policy_entry.name] = "recovery_vendor:sepolicy patched for recovery and loop payload access"
        for entry in context_entries:
            output[entry.name] = entry
            origins[entry.name] = f"recovery_vendor:stock:{entry.name}"

    crypto_report = None
    if crypto_dependencies:
        crypto_files, crypto_report = collect_crypto_payload(capture, crypto_dependencies)
        for entry, source in crypto_files:
            if entry.name in output and output[entry.name] != entry:
                raise ValueError(f"Crypto payload conflicts with touch runtime: {entry.name}")
            output[entry.name] = entry
            origins[entry.name] = source
        dependencies.update(crypto_report["dependency_edges"])
    ramdisk_format = compression_format(stock_images["recovery_ramdisk"].ramdisk)
    payload = compress(write(output.values()), ramdisk_format)
    report = {"device": "Huawei Mate 50", "model": "CET-AL00", "codename": "cetus",
              "stock_image_sha256": sources, "touch_firmware_files": firmware_count,
              "payload_compression": ramdisk_format,
              "downloaded_dependencies": downloaded, "runtime_provided_libraries": ["ld-android.so"],
              "dependency_edges": dependencies,
              "files": [{"path": name, "source": origins[name], "size": len(entry.data),
                         "sha256": hashlib.sha256(entry.data).hexdigest()}
                        for name, entry in sorted(output.items())]}
    if crypto_report:
        report["crypto_runtime"] = crypto_report
    if recovery_selinux:
        report["recovery_selinux"] = recovery_selinux
    return stock_images, payload, report


def remove_unused_orangefox_bash(files):
    """Apply FOX_REMOVE_BASH to existing source images after checking runtime users."""
    bash_paths = {"sbin/bash", "system/bin/bash"}
    omitted_paths = bash_paths | {"etc/bash.bashrc", "system/etc/bash.bashrc"}
    if bash_paths.intersection(files):
        shell = files.get("system/bin/sh")
        if shell is None or not shell.is_file or not shell.mode & 0o111:
            raise ValueError("OrangeFox Bash removal requires an executable /system/bin/sh")
        bash_command = re.compile(
            rb"(?:^#!|^|[\s;&|()])(?:/(?:sbin|system/bin|bin|usr/bin)/)?bash(?=$|[\s;&|()])", re.MULTILINE)
        for name, entry in files.items():
            if name in omitted_paths:
                continue
            if stat.S_ISLNK(entry.mode):
                target = entry.data.decode()
                resolved = posixpath.normpath(target.lstrip("/") if target.startswith("/")
                                             else posixpath.join(posixpath.dirname(name), target))
                if resolved in bash_paths:
                    raise ValueError(f"OrangeFox Bash is required by symlink {name}")
            elif entry.is_file and b"\0" not in entry.data and bash_command.search(entry.data):
                raise ValueError(f"OrangeFox Bash is required by runtime file {name}")

    omitted = []
    for name in sorted(omitted_paths):
        entry = files.pop(name, None)
        if entry is not None:
            omitted.append({"path": name, "size": len(entry.data),
                            "sha256": hashlib.sha256(entry.data).hexdigest()})
    return omitted


def remove_optional_lpdump(files):
    """Apply TW_EXCLUDE_LPDUMP after checking the remaining ELF dependency graph."""
    omitted_paths = {
        "system/bin/lpdump", "system/bin/lpdumpd", "system/etc/init/lpdumpd.rc",
        "system/lib64/liblpdump.so", "system/lib64/liblpdump_interface-cpp.so",
        "system/lib64/libprotobuf-cpp-full.so",
    }
    omitted_libraries = {PurePosixPath(name).name for name in omitted_paths if name.endswith(".so")}
    for name, entry in files.items():
        if name in omitted_paths or not entry.is_file or not entry.data.startswith(b"\x7fELF"):
            continue
        required = omitted_libraries.intersection(ElfFile(entry.data).needed_libraries())
        if required:
            raise ValueError(f"OrangeFox lpdump removal would break {name}: {sorted(required)}")
    omitted = []
    for name in sorted(omitted_paths):
        entry = files.pop(name, None)
        if entry is not None:
            omitted.append({"path": name, "size": len(entry.data),
                            "sha256": hashlib.sha256(entry.data).hexdigest()})
    return omitted


def compact_orangefox_terminfo(files):
    """Keep common recovery terminals and the historical nano wrapper's pcansi entry."""
    prefix = "system/etc/terminfo/"
    terminal_names = {"linux", "ansi", "dumb", "pcansi", "vt100", "vt102", "vt220",
                      "xterm", "xterm-256color", "screen", "screen-256color", "tmux",
                      "tmux-256color"}
    kept = {name for name, entry in files.items() if name.startswith(prefix)
            and not stat.S_ISDIR(entry.mode) and PurePosixPath(name).name in terminal_names}
    if any(name.startswith(prefix) for name in files) and "system/bin/nano" in files:
        if not any(PurePosixPath(name).name == "pcansi" for name in kept):
            raise ValueError("OrangeFox nano requires the pcansi terminal description")
    pending = deque(sorted(kept))
    while pending:
        name = pending.popleft()
        entry = files[name]
        if not stat.S_ISLNK(entry.mode):
            continue
        target = entry.data.decode()
        target = posixpath.normpath(target.lstrip("/") if target.startswith("/")
                                    else posixpath.join(posixpath.dirname(name), target))
        if not target.startswith(prefix) or target not in files:
            raise ValueError(f"OrangeFox terminal description has an invalid target: {name}")
        if target not in kept:
            kept.add(target)
            pending.append(target)
    omitted = []
    for name in sorted(files):
        entry = files[name]
        if name.startswith(prefix) and not stat.S_ISDIR(entry.mode) and name not in kept:
            del files[name]
            omitted.append({"path": name, "size": len(entry.data),
                            "sha256": hashlib.sha256(entry.data).hexdigest()})
    return omitted


def compact_orangefox_resources(files):
    """Fit the OrangeFox theme into Cetus's 40 MiB recovery ramdisk."""
    recovery = files.get("system/bin/recovery")
    if recovery is None or not any(identifier in recovery.data for identifier in (
            b"ro.orangefox.release.version", b"ro.orangefox.version")):
        return files, {}

    packed_files = dict(files)
    removed_shell_files = remove_unused_orangefox_bash(packed_files)
    removed_lpdump_files = remove_optional_lpdump(packed_files)
    removed_terminfo_files = compact_orangefox_terminfo(packed_files)
    executable_repairs = []
    for name, entry in list(packed_files.items()):
        if (name.startswith(("sbin/", "FFiles/")) and entry.is_file
                and entry.data.startswith((b"#!", b"\x7fELF")) and entry.mode & 0o111 != 0o111):
            mode = entry.mode | 0o111
            packed_files[name] = Entry(name, mode, entry.uid, entry.gid, entry.data)
            executable_repairs.append({"path": name, "old_mode": oct(entry.mode),
                                       "mode": oct(mode)})
    kept_fonts = {
        "DroidSansFallback.ttf", "Roboto-Regular.ttf", "Roboto-Medium.ttf",
        "GoogleSans-Regular.ttf", "GoogleSans-Medium.ttf",
    }
    # R57 also supplies platform fonts that the pinned historical theme omits.
    # Keep its Fira Code console face when DroidSansMono is unavailable.
    monospace_font = ("DroidSansMono.ttf" if "twres/fonts/DroidSansMono.ttf" in files
                      else "FiraCode-Regular.ttf")
    kept_fonts.add(monospace_font)
    if "twres/fonts/RobotoCondensed-Regular.ttf" in files:
        kept_fonts.add("RobotoCondensed-Regular.ttf")
    for name in sorted(kept_fonts):
        entry = files.get("twres/fonts/" + name)
        if entry is None or not entry.is_file:
            raise ValueError(f"OrangeFox compaction requires the default font {name}")

    # This historical theme names Traditional Chinese zn_TW.xml.
    language_files = {"en.xml", "zh_CN.xml", "zh_TW.xml", "zn_TW.xml"}
    removed_languages = []
    font_aliases = []
    for name, entry in sorted(files.items()):
        basename = PurePosixPath(name).name
        if (name.startswith("twres/languages/") and name.endswith(".xml")
                and basename not in language_files):
            del packed_files[name]
            removed_languages.append({"path": name, "size": len(entry.data),
                                      "sha256": hashlib.sha256(entry.data).hexdigest()})
        if name.startswith("twres/fonts/") and name.endswith(".ttf") and basename not in kept_fonts:
            if basename.startswith("FiraCode"):
                target = monospace_font
            elif basename.startswith(("NotoSansCJK", "Sinhala", "ae_Cortoba")):
                target = "DroidSansFallback.ttf"
            elif "Medium" in basename:
                target = "Roboto-Medium.ttf"
            else:
                target = "Roboto-Regular.ttf"
            # Keep old theme font paths resolvable after replacing optional faces.
            packed_files[name] = Entry(name, stat.S_IFLNK | 0o777, entry.uid, entry.gid,
                                       target.encode())
            font_aliases.append({"path": name, "target": target, "size": len(entry.data),
                                 "sha256": hashlib.sha256(entry.data).hexdigest()})

    customization_path = "twres/pages/customization.xml"
    customization = files.get(customization_path)
    ui = files.get("twres/ui.xml")
    if customization is None and ui is not None:
        for include in ET.fromstring(ui.data).findall(".//include/*"):
            for attribute in ("name", "default"):
                included_path = posixpath.normpath(posixpath.join(
                    "twres", include.get(attribute, ""))).lstrip("/")
                if included_path == customization_path:
                    raise ValueError("OrangeFox theme references a missing font selection page")

    def keep_available_font(match):
        block = match.group(0)
        listbox = ET.fromstring(block)
        data = listbox.find("data")
        if data is None or data.get("name") != "theme_font_tmp":
            return block
        selected = listbox.find("listitem")
        if selected is None or not selected.text or not selected.text.strip():
            raise ValueError("OrangeFox font selection has an unrecognized list item")
        return block if selected.text.strip() in ("Roboto", "GoogleSans") else ""

    if customization is not None:
        text = re.sub(r"<listbox\b[^>]*>.*?</listbox\s*>", keep_available_font,
                      customization.data.decode(), flags=re.DOTALL)
        ET.fromstring(text)
        packed_files[customization_path] = Entry(customization_path, customization.mode,
                                                customization.uid, customization.gid, text.encode())
    languages = sorted(PurePosixPath(name).stem for name in packed_files
                       if name.startswith("twres/languages/")
                       and PurePosixPath(name).name in language_files)
    report = {"languages": languages, "kept_fonts": sorted(kept_fonts),
              "removed_languages": removed_languages, "font_aliases": font_aliases,
              "removed_shell_files": removed_shell_files,
              "removed_lpdump_files": removed_lpdump_files,
              "removed_terminfo_files": removed_terminfo_files,
              "executable_repairs": executable_repairs}
    return packed_files, report


def refresh_reflash_manifests(files):
    """Describe the final payload used by OrangeFox's current-recovery installer."""
    list_path = "ramdisk-files.txt"
    hash_path = "ramdisk-files.sha256sum"
    recovery = files.get("system/bin/recovery")
    is_orangefox = recovery and any(identifier in recovery.data for identifier in (
        b"ro.orangefox.release.version", b"ro.orangefox.version"))
    if not is_orangefox and list_path not in files and hash_path not in files:
        return files

    packed_files = dict(files)
    for name in (list_path, hash_path):
        packed_files[name] = Entry(name, stat.S_IFREG | 0o644, 0, 0, b"")
    names = set()
    for entry in packed_files.values():
        path = PurePosixPath(entry.name)
        if "\n" in entry.name or "\r" in entry.name:
            raise ValueError(f"Recovery reflash manifest cannot encode path {entry.name!r}")
        names.add(str(path))
        names.update(str(parent) for parent in path.parents if str(parent) != ".")

    file_list = "".join("./" + name + "\n" for name in sorted(names)).encode()
    packed_files[list_path] = Entry(list_path, stat.S_IFREG | 0o644, 0, 0, file_list)
    hashes = [
        hashlib.sha256(entry.data).hexdigest() + "  ./" + str(PurePosixPath(entry.name)) + "\n"
        for entry in sorted(packed_files.values(), key=lambda entry: entry.name)
        if entry.is_file and entry.name != hash_path
    ]
    packed_files[hash_path] = Entry(hash_path, stat.S_IFREG | 0o644, 0, 0,
                                    "".join(hashes).encode())
    return packed_files


def pack_orangefox_ramdisk(files, factory_ramdisk):
    """Keep the factory compression for concatenated Huawei recovery ramdisks."""
    packed_files = dict(files)
    removed_resources = []
    recovery = files.get("system/bin/recovery")
    if "twres/ui.xml" in files and recovery and b"/twres/" in recovery.data:
        # OrangeFox uses its own wipe pages in /twres. These AOSP localized captions
        # consume enough space to prevent the legacy-LZ4 image fitting the partition.
        for name in ("res/images/wipe_data_menu_header_text.png",
                     "res/images/wipe_data_confirmation_text.png"):
            entry = packed_files.pop(name, None)
            if entry:
                removed_resources.append({"path": name, "size": len(entry.data),
                                          "sha256": hashlib.sha256(entry.data).hexdigest()})
    packed_files = refresh_reflash_manifests(packed_files)
    ramdisk_format = compression_format(factory_ramdisk)
    ramdisk = compress(write(packed_files.values()), ramdisk_format)
    return ramdisk, ramdisk_format, removed_resources


def read_recovery_ramdisk(ramdisk):
    """Reject ambiguous paths rather than silently retaining the last cpio member."""
    files = {}
    for entry in entries(decompress(ramdisk)):
        if entry.name in files:
            raise ValueError(f"Duplicate recovery ramdisk path: {entry.name}")
        files[entry.name] = entry
    return files


def orangefox_executable(files):
    recovery = files.get("system/bin/recovery")
    if not recovery or not recovery.is_file or not recovery.mode & 0o111:
        raise ValueError("OrangeFox requires executable system/bin/recovery")
    binary = recovery.data
    if (not any(key in binary for key in (b"ro.orangefox.version\0", b"ro.orangefox.release.version\0"))
            or b"\0R12.1\0" not in binary):
        raise ValueError("Cetus requires OrangeFox R12.1; other recovery builds are not supported")
    elf = ElfFile(binary)
    if (elf.bits, elf.machine, elf.endian) != (64, 183, "<"):
        raise ValueError("OrangeFox recovery must be ARM64 little-endian")
    return binary, elf


def recovery_identity(files):
    """Validate the five prop sources concatenated into Cetus recovery's prop.default."""
    props = files.get("prop.default")
    if not props or not props.is_file:
        raise ValueError("Cetus recovery requires regular prop.default")
    binary, _ = orangefox_executable(files)
    flavor, product = "orangefox", "fox_cetus"
    fields = {"device": "cetus", "model": "Huawei Mate 50", "name": product}
    sources = ("system", "system_ext", "product", "vendor", "odm")
    expected = {f"ro.product.{source}.{field}": value
                for source in sources for field, value in fields.items()}
    expected.update({"ro.board.platform": "taro", "ro.product.first_api_level": "31"})
    # Explicit global properties override Android's partition-based selection.
    required = set(expected)
    expected.update({"ro.product." + field: value for field, value in fields.items()})
    for line in props.data.decode("utf-8").splitlines():
        key, _, value = line.partition("=")
        key = key.strip()
        if key in expected:
            if value.strip() != expected[key]:
                raise ValueError(f"{flavor} identity mismatch: {key}={value!r}")
            required.discard(key)
    if required:
        raise ValueError("Missing recovery identity: " + ", ".join(sorted(required)))
    return {"flavor": flavor, "product": product, "device": fields["device"],
            "model": fields["model"], "platform": expected["ro.board.platform"],
            "sources": list(sources), "prop_sha256": hashlib.sha256(props.data).hexdigest(),
            "executable_sha256": hashlib.sha256(binary).hexdigest()}


DIAGNOSTIC_MARKER = "cetus-recovery-init-diagnostics"


def install_recovery_identity(files):
    identity = recovery_identity(files)
    marker = files.get(DIAGNOSTIC_MARKER)
    if not marker or not marker.is_file or not marker.data.strip():
        raise ValueError("Missing Cetus recovery diagnostic marker")
    if not re.fullmatch(rb"cetus-r[0-9]+-orangefox-r12\.1-fbe-startup-guard\n", marker.data):
        raise ValueError("Expected the OrangeFox diagnostic marker")
    identity["diagnostic_marker"] = marker.data.decode("ascii").strip()
    return identity


def verify_packed_recovery_identity(files, expected):
    actual = recovery_identity(files)
    marker = files.get(DIAGNOSTIC_MARKER)
    if not marker or not marker.is_file or marker.data != (expected["diagnostic_marker"] + "\n").encode():
        raise ValueError("Packed recovery diagnostic marker mismatch")
    if {**actual, "diagnostic_marker": expected["diagnostic_marker"]} != expected:
        raise ValueError("Packed recovery identity mismatch")


def validate_recovery_entrypoint(files):
    entry = files.get("init")
    if entry is None or not entry.is_file or entry.mode & 0o111 == 0:
        raise ValueError("Cetus recovery requires a regular executable static first-stage init")
    data = entry.data
    if (len(data) < 64 or data[:6] != b"\x7fELF\x02\x01"
            or struct.unpack_from("<HH", data, 16) != (2, 183)):
        raise ValueError("Cetus recovery first-stage init must be a static arm64 ELF executable")
    offset = struct.unpack_from("<Q", data, 32)[0]
    size, count = struct.unpack_from("<HH", data, 54)
    if size < 56 or count == 0 or offset < 64 or offset + size * count > len(data):
        raise ValueError("Cetus recovery first-stage init has invalid ELF program headers")
    program_types = [struct.unpack_from("<I", data, offset + index * size)[0]
                     for index in range(count)]
    if 3 in program_types or 2 in program_types:
        raise ValueError("Cetus recovery first-stage init must be statically linked")


def select_recovery_ramdisk_runtime_files(payload_files):
    runtime_prefixes = (
        "cetus/bin/", "cetus/lib64/", "cetus/crypto/",
        "vendor/lib64/hw/", "vendor/etc/vintf/",
    )
    return {
        name: entry for name, entry in payload_files.items()
        if name.startswith(runtime_prefixes)
        or name == "vendor/etc/gpfspath_oem_config.xml"
    }


def recovery_bootstrap_modules(files, usb_modules):
    """Keep first-stage and USB module dependency closures outside the archive."""
    modules = {PurePosixPath(name).stem.replace("-", "_"): name
               for name in files if name.startswith("lib/modules/") and name.endswith(".ko")}
    dependencies = {}
    for line in files["lib/modules/modules.dep"].data.decode().splitlines():
        name, required = line.split(":", 1)
        dependencies[name.lstrip("/")] = [path.lstrip("/") for path in required.split()]
    soft_dependencies = {}
    for line in files["lib/modules/modules.softdep"].data.decode().splitlines():
        fields = line.split("#", 1)[0].split()
        if fields:
            soft_dependencies.setdefault(fields[1].replace("-", "_"), []).extend(
                name.replace("-", "_") for name in fields[2:]
                if name not in ("pre:", "post:"))
    roots = list(usb_modules)
    for name in ("modules.load", "modules.load.recovery"):
        roots.extend(line.split("#", 1)[0].strip()
                     for line in files["lib/modules/" + name].data.decode().splitlines()
                     if line.split("#", 1)[0].strip())
    pending = deque(roots)
    retained = set()
    while pending:
        name = pending.popleft()
        canonical = PurePosixPath(name).stem.replace("-", "_")
        path = modules.get(canonical)
        if path is None or path not in dependencies:
            raise ValueError(f"Missing bootstrap module or dependency {name}")
        if path in retained:
            continue
        retained.add(path)
        pending.extend(dependencies[path])
        # Captured soft dependencies can mention modules absent from both images.
        pending.extend(modules[name] for name in soft_dependencies.get(canonical, [])
                       if name in modules)
    return retained


def compress_recovery_runtime(files, usb_modules, runtime_busybox=None):
    """Create a reproducible inner XZ archive while retaining recovery diagnostics."""
    bootstrap_modules = recovery_bootstrap_modules(files, usb_modules)
    selected = select_recovery_ramdisk_runtime_files(files)
    selected.update({name: entry for name, entry in files.items()
                     if name.startswith("lib/modules/") and name.endswith(".ko")
                     and name not in bootstrap_modules})
    if not selected:
        return files, {}
    busybox = files.get("sbin/busybox")
    if runtime_busybox is not None:
        busybox = Entry("sbin/busybox", stat.S_IFREG | 0o755, 0, 0,
                        runtime_busybox.read_bytes())
    try:
        validate_recovery_entrypoint({"init": busybox})
    except ValueError as error:
        raise ValueError("Runtime extraction requires an executable static ARM64 BusyBox") from error
    for applet in (b"sh", b"tar", b"xz", b"sha256sum", b"cp", b"rm", b"mkdir"):
        if b"\0" + applet + b"\0" not in busybox.data:
            raise ValueError(f"Recovery BusyBox is missing {applet.decode()}")
    for name in ("system/bin/cetus-runtime-unpack", "init.recovery.qcom.rc"):
        if name not in files or not files[name].is_file:
            raise ValueError(f"Runtime extraction configuration is missing {name}")
    if b"exec_start cetus-runtime-unpack" not in files["init.recovery.qcom.rc"].data:
        raise ValueError("Runtime extraction must finish before early-init module loading")
    members = dict(selected)
    for name in selected:
        path = PurePosixPath(name)
        if (path.is_absolute() or ".." in path.parts or str(path) != name
                or not re.fullmatch(r"[A-Za-z0-9_./@+-]+", name)):
            raise ValueError(f"Unsafe compressed runtime path {name!r}")
        for parent in path.parents:
            parent_name = str(parent)
            if parent_name == ".":
                continue
            entry = files.get(parent_name, Entry(parent_name, stat.S_IFDIR | 0o755, 0, 0, b""))
            if not stat.S_ISDIR(entry.mode):
                raise ValueError(f"Compressed runtime ancestor must be a directory: {parent_name}")
            members[parent_name] = entry
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.USTAR_FORMAT) as archive:
        for name, entry in sorted(members.items()):
            member = tarfile.TarInfo(name)
            member.mode = stat.S_IMODE(entry.mode)
            member.uid = entry.uid
            member.gid = entry.gid
            member.mtime = 0
            if entry.is_file:
                member.size = len(entry.data)
                archive.addfile(member, io.BytesIO(entry.data))
            elif stat.S_ISDIR(entry.mode):
                member.type = tarfile.DIRTYPE
                archive.addfile(member)
            elif stat.S_ISLNK(entry.mode):
                member.type = tarfile.SYMTYPE
                member.linkname = entry.data.decode("utf-8")
                archive.addfile(member)
            else:
                raise ValueError(f"Unsupported compressed runtime file type: {name}")
    archive_data = lzma.compress(buffer.getvalue(), format=lzma.FORMAT_XZ,
                                 check=lzma.CHECK_CRC32, preset=8)
    archive_path = "cetus/runtime.tar.xz"
    digest = hashlib.sha256(archive_data).hexdigest()
    hashes = "".join(hashlib.sha256(entry.data).hexdigest() + "  ./" + name + "\n"
                     for name, entry in sorted(selected.items()) if entry.is_file)
    packed_files = {name: entry for name, entry in files.items() if name not in selected}
    packed_files[busybox.name] = busybox
    for name, data in (
            (archive_path, archive_data),
            (archive_path + ".sha256", (digest + "  ./" + archive_path + "\n").encode()),
            ("cetus/runtime-files.sha256", hashes.encode())):
        if name in files:
            raise ValueError(f"Compressed runtime output conflicts with {name}")
        packed_files[name] = Entry(name, stat.S_IFREG | 0o644, 0, 0, data)
    report = {
        "archive": archive_path,
        "format": "ustar+xz",
        "xz_preset": 8,
        "xz_integrity_check": "CRC32",
        "archive_bytes": len(archive_data),
        "archive_sha256": digest,
        "uncompressed_file_bytes": sum(len(entry.data) for entry in selected.values()),
        "files": sorted(selected),
        "archived_modules": sorted(name for name in selected if name.endswith(".ko")),
        "bootstrap_modules": sorted(bootstrap_modules),
        "busybox": {
            "source": str(runtime_busybox) if runtime_busybox is not None else "source recovery ramdisk",
            "size": len(busybox.data),
            "sha256": hashlib.sha256(busybox.data).hexdigest(),
            "static_arm64": True,
        },
        "extraction_stage": "synchronous early-init before cetus-module-load",
        "device_extraction": "unverified",
    }
    return packed_files, report


def verify_packed_runtime(packed, original, report):
    """Check the final split image against the inputs used for early-init, without extraction."""
    def require_file(name):
        entry = packed.get(name)
        if not entry or not entry.is_file:
            raise ValueError(f"Missing packed runtime file: {name}")
        return entry.data

    bootstrap = set(report["bootstrap_modules"])
    modules = {name for name in original if name.startswith("lib/modules/") and name.endswith(".ko")}
    archived = modules - bootstrap
    if (not bootstrap <= modules or sorted(bootstrap) != report["bootstrap_modules"]
            or sorted(archived) != report["archived_modules"]
            or sorted(set(select_recovery_ramdisk_runtime_files(original)) | archived) != report["files"]):
        raise ValueError("Runtime inventory differs from original inputs")
    for name in [*report["bootstrap_modules"], "init.recovery.qcom.rc",
                 "system/bin/cetus-runtime-unpack", "lib/modules/modules.dep",
                 "lib/modules/modules.softdep", "lib/modules/modules.load",
                 "lib/modules/modules.load.recovery", "lib/modules/modules.load.cetus"]:
        if name not in original or packed.get(name) != original[name]:
            raise ValueError(f"Packed bootstrap input changed: {name}")
    busybox = require_file("sbin/busybox")
    if (not packed["sbin/busybox"].mode & 0o111
            or hashlib.sha256(busybox).hexdigest() != report["busybox"]["sha256"]):
        raise ValueError("Packed runtime BusyBox mismatch")
    path = "cetus/runtime.tar.xz"
    data = require_file(path)
    digest = hashlib.sha256(data).hexdigest()
    if (digest != report["archive_sha256"] or len(data) != report["archive_bytes"]
            or require_file(path + ".sha256") != f"{digest}  ./{path}\n".encode()):
        raise ValueError("Packed runtime archive mismatch")

    expected = {name: original[name] for name in report["files"]}
    for name, entry in list(expected.items()):
        if not stat.S_ISDIR(entry.mode) and name in packed:
            raise ValueError(f"Runtime file shadows a packed path: {name}")
        for parent in PurePosixPath(name).parents:
            if parent != PurePosixPath("."):
                key = str(parent)
                expected[key] = original.get(key, Entry(key, stat.S_IFDIR | 0o755, 0, 0, b""))
    hashes = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r|xz") as archive:
        for member in archive:
            entry = expected.pop(member.name, None)
            if (not entry or (member.mode, member.uid, member.gid) !=
                    (stat.S_IMODE(entry.mode), entry.uid, entry.gid)):
                raise ValueError(f"Unexpected runtime member or metadata: {member.name}")
            if member.isfile() and entry.is_file and member.size == len(entry.data):
                payload = archive.extractfile(member).read()
                if payload == entry.data:
                    hashes[member.name] = hashlib.sha256(payload).hexdigest()
                    continue
            elif member.isdir() and stat.S_ISDIR(entry.mode):
                continue
            elif (member.issym() and stat.S_ISLNK(entry.mode)
                  and member.linkname.encode() == entry.data):
                continue
            raise ValueError(f"Runtime member differs from its input: {member.name}")
    if expected:
        raise ValueError(f"Missing runtime member: {min(expected)}")
    manifest = "".join(f"{digest}  ./{name}\n" for name, digest in sorted(hashes.items()))
    if require_file("cetus/runtime-files.sha256") != manifest.encode():
        raise ValueError("Packed runtime file hashes mismatch")
    refreshed = refresh_reflash_manifests(packed)
    for name in ("ramdisk-files.txt", "ramdisk-files.sha256sum"):
        if require_file(name) != refreshed[name].data:
            raise ValueError(f"Packed OrangeFox manifest mismatch: {name}")
    return {"regular_files": len(hashes), "bootstrap_modules": len(report["bootstrap_modules"]),
            "archived_modules": len(report["archived_modules"]), "manifests_verified": True}


def install_recovery_policy(files, policy_entry):
    policy_path = "sepolicy"
    if ("cetus-recovery-init-diagnostics" in files
            and b"/cetus/sepolicy" in files["system/bin/init"].data):
        policy_path = "cetus/sepolicy"
        files.pop("sepolicy", None)
    files[policy_path] = Entry(policy_path, policy_entry.mode, policy_entry.uid,
                               policy_entry.gid, policy_entry.data)
    return policy_path


def verify_packed_recovery_policy(ramdisk, policy_path, expected_sha256):
    return check_recovery_policy_entries(read_recovery_ramdisk(ramdisk), policy_path, expected_sha256)


def check_recovery_policy_entries(packed_files, policy_path, expected_sha256):
    packed_policy = packed_files.get(policy_path)
    if (packed_policy is None or not packed_policy.is_file
            or hashlib.sha256(packed_policy.data).hexdigest() != expected_sha256):
        raise ValueError("Packed recovery ramdisk policy does not match the validated candidate")
    return {
        "packed_policy_path": policy_path,
        "packed_policy_sha256": expected_sha256,
        "packed_policy_verified": True,
    }


def describe_data_decryption(vendor_files, ramdisk_files):
    crypto_paths = {name for name, entry in vendor_files.items()
                    if name.startswith("cetus/crypto/") and entry.is_file}
    if not crypto_paths:
        return "Huawei wrapped-key FBE support pending"
    if ramdisk_files is not None and crypto_paths.issubset(ramdisk_files):
        return ("Huawei wrapped-key FBE runtime packaged in recovery_vendor and "
                "recovery_ramdisk. Device decryption validation pending")
    return ("Huawei wrapped-key FBE runtime packaged in recovery_vendor only. "
            "Recovery ramdisk deployment and device decryption validation pending")


def gate_recovery_adb_on_udc(files):
    """Defer recovery USB gadget setup until Cetus has a bound physical UDC."""
    path = "system/etc/init/hw/init.rc"
    entry = files.get(path)
    if entry is None or not entry.is_file:
        raise ValueError("OrangeFox ramdisk is missing its generic recovery init file")

    data = entry.data
    adb_early = (
        b"on fs && property:ro.debuggable=1\n"
        b"    setprop sys.usb.config adb\n"
    )
    adb_ready = (
        b"on property:sys.cetus.usb.controller_ready=1 && property:ro.debuggable=1\n"
        b"    setprop sys.usb.config adb\n"
    )
    early_count = data.count(adb_early)
    ready_count = data.count(adb_ready)
    if early_count == 1 and ready_count == 0:
        data = data.replace(adb_early, adb_ready, 1)
    elif early_count != 0 or ready_count != 1:
        raise ValueError("Unexpected OrangeFox ADB init trigger. Refusing to change USB ordering")

    configfs_early = b"on fs && property:sys.usb.configfs=1\n"
    configfs_deferred = b"on property:sys.usb.configfs=1\n"
    configfs_ready = b"    setprop sys.cetus.usb.configfs_ready 1\n"
    configfs_end = (
        b"    mkdir /config/usb_gadget/g1/configs/b.1/strings/0x409 0770 shell shell\n"
    )
    early_count = data.count(configfs_early)
    deferred_count = data.count(configfs_deferred)
    ready_count = data.count(configfs_ready)
    if early_count == 1 and deferred_count == 0 and ready_count == 0:
        if data.count(configfs_end) != 1:
            raise ValueError("Unexpected OrangeFox ConfigFS init body. Refusing to defer USB setup")
        data = data.replace(configfs_early, configfs_deferred, 1)
        data = data.replace(configfs_end, configfs_end + configfs_ready, 1)
    elif early_count != 0 or deferred_count != 1 or ready_count != 1:
        raise ValueError("Unexpected OrangeFox ConfigFS init trigger. Refusing to change USB ordering")

    functionfs_commands = (
        b"    mkdir /dev/usb-ffs 0770 shell shell\n"
        b"    mkdir /dev/usb-ffs/adb 0770 shell shell\n"
        b"    mount functionfs adb /dev/usb-ffs/adb uid=2000,gid=2000\n"
        b"    mkdir /dev/usb-ffs/fastboot 0770 system system\n"
        b"    mount functionfs fastboot /dev/usb-ffs/fastboot "
        b"rmode=0770,fmode=0660,uid=1000,gid=1000\n"
    )
    pstore = b"on fs\n    mount pstore pstore /sys/fs/pstore\n"
    functionfs_early = pstore + functionfs_commands
    functionfs_deferred = (
        pstore + b"\n" +
        b"on property:sys.cetus.usb.configfs_ready=1\n" +
        functionfs_commands
    )
    early_count = data.count(functionfs_early)
    deferred_count = data.count(functionfs_deferred)
    if early_count == 1 and deferred_count == 0:
        data = data.replace(functionfs_early, functionfs_deferred, 1)
    elif early_count != 0 or deferred_count != 1:
        raise ValueError("Unexpected OrangeFox FunctionFS init action. Refusing to change USB ordering")

    # The factory policy only relaxes recovery. Run these ramdisk daemons
    # in that domain, including logd whose executable keeps a rootfs label.
    logd_path = "init.recovery.logd.rc"
    logd_entry = files.get(logd_path)
    if logd_entry is None or not logd_entry.is_file:
        raise ValueError("OrangeFox ramdisk is missing its recovery logd init file")

    updated_entries = {}
    for service_path, service_entry, service_data, daemon in (
        (path, entry, data, b"adbd"),
        (logd_path, logd_entry, logd_entry.data, b"logd"),
    ):
        services = re.findall(
            rb"(?m)^service " + daemon + rb" [^\n]+\n(?:[ \t]+[^\n]*\n)*",
            service_data,
        )
        if len(services) != 1:
            raise ValueError(f"Expected one OrangeFox {daemon.decode()} service")
        service = services[0]
        patched_service, label_count = re.subn(
            rb"(?m)^([ \t]+)seclabel[ \t]+[^\n]+\n",
            rb"\1seclabel u:r:recovery:s0\n", service,
        )
        if label_count != 1:
            raise ValueError(f"Expected one OrangeFox {daemon.decode()} service seclabel")
        if daemon == b"adbd":
            # init already assigns recovery, so adbd needs no root-time setcon().
            patched_service = re.sub(
                rb"[ \t]+--root_seclabel(?:=|[ \t]+)[^ \t\n]+",
                b"", patched_service,
            )
        # Capture linker and daemon stderr before the logd socket is ready.
        if not re.search(rb"(?m)^[ \t]+stdio_to_kmsg[ \t]*$", patched_service):
            patched_service += b"    stdio_to_kmsg\n"
        updated_entries[service_path] = Entry(
            service_path, service_entry.mode, service_entry.uid, service_entry.gid,
            service_data.replace(service, patched_service, 1),
        )
    files.update(updated_entries)


def verify_recovery_vbmeta(candidate, factory, avbtool):
    if candidate.stat().st_size != factory.stat().st_size:
        raise ValueError("Recovery VBMeta candidate size differs from the factory partition")
    requested_tool = str(avbtool or os.environ.get("AVBTOOL", "avbtool"))
    tool_path = Path(shutil.which(requested_tool) or requested_tool).resolve()
    if not tool_path.is_file():
        raise FileNotFoundError("Set AVBTOOL or --avbtool to the AOSP avbtool.py path")

    def image_info(image):
        result = subprocess.run(
            [sys.executable, str(tool_path), "info_image", "--image", str(image)],
            check=True, capture_output=True, text=True)
        return result.stdout

    descriptor_pattern = re.compile(
        r"Chain Partition descriptor:\s+Partition Name:\s+(\S+)\s+"
        r"Rollback Index Location:\s+(\d+)\s+"
        r"Public key \(sha1\):\s+(\S+)(?:\s+Flags:\s+(\d+))?")

    def chain_descriptors(text):
        descriptors = [
            (name, int(location), public_key, int(flags or 0))
            for name, location, public_key, flags in descriptor_pattern.findall(text)
        ]
        if not descriptors:
            raise ValueError("Recovery VBMeta image has no chained partition descriptors")
        return sorted(descriptors)

    factory_info = image_info(factory)
    candidate_info = image_info(candidate)
    if chain_descriptors(candidate_info) != chain_descriptors(factory_info):
        raise ValueError("Recovery VBMeta chain descriptors differ from the factory image")
    if not re.search(r"(?m)^Algorithm:\s+NONE\s*$", candidate_info):
        raise ValueError("Recovery VBMeta must use the unlocked NONE algorithm")
    if not re.search(r"(?m)^Flags:\s+3\s*$", candidate_info):
        raise ValueError("Recovery VBMeta must set flags 3 for the unlocked recovery chain")
    return {
        "size": candidate.stat().st_size,
        "sha256": hashlib.sha256(candidate.read_bytes()).hexdigest(),
        "algorithm": "NONE",
        "flags": 3,
        "chain_descriptors_match_factory": True,
        "device_boot": "unverified",
    }


def validate_recovery_fbe_provider(files):
    """Only the locked, integrated OrangeFox R12.1 provider is supported."""
    recovery_path = "system/bin/recovery"
    binary, elf = orangefox_executable(files)
    kind = "orangefox"
    marker = files.get(DIAGNOSTIC_MARKER)
    if marker is None or not marker.is_file or not marker.data.strip():
        raise ValueError("OrangeFox is missing the Cetus FBE runtime guard file")
    lock_message = b"Cetus stock FBE decryption pending; /data remains encrypted and locked"
    if not all(key in binary for key in (b"/cetus-recovery-init-diagnostics", lock_message,
                                        b"Cetus stock FBE user decryption pending; keeping /data locked")):
        raise ValueError(f"{kind} is missing compiled Cetus FBE guards")

    # OrangeFox links libvold into recovery. A provider is not
    # evidence of decryption: this bring-up build must keep stock FBE locked.
    required = {
        "Decrypt_DE", "Decrypt_User",
        "_Z34fscrypt_initialize_systemwide_keysv",
        "_Z23fscrypt_unlock_user_keyjiRKNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEE",
        "_Z28fscrypt_prepare_user_storageRKNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEEjii",
    }
    defined = {symbol.name for symbol in elf.dynamic_symbols()
               if 0 < symbol.section_index < len(elf.sections) and symbol.binding == 1
               and symbol.visibility in (0, 3)}
    missing = required - defined
    if missing:
        raise ValueError(f"{kind} integrated FBE provider is missing defined symbols: "
                         + ", ".join(sorted(missing)))
    return {"implementation": kind + "-integrated-vold", "path": recovery_path,
            "sha256": hashlib.sha256(binary).hexdigest(),
            "defined_symbols": sorted(required)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--orangefox-image", type=Path, required=True,
                        help="Compiled kernel-free OrangeFox R12.1 recovery.img")
    parser.add_argument("--recovery-kernel", type=Path,
                        help="ARM64 Image to package into the factory recovery boot image")
    parser.add_argument("--kernel-build-report", type=Path,
                        help="build.json used to verify --recovery-kernel provenance")
    parser.add_argument("--recovery-vbmeta-template", type=Path,
                        help="Validated unlocked recovery_vbmeta image with factory chain descriptors")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dependency-cache", type=Path)
    parser.add_argument("--crypto-dependencies", type=Path, help="Factory crypto snapshot from collect_recovery_crypto.py")
    parser.add_argument("--runtime-busybox", type=Path,
                        help="Static ARM64 BusyBox with tar/XZ and SHA256 for early runtime extraction")
    parser.add_argument("--stock-permissive-policy", type=Path,
                        help="Factory policy with recovery permissive and scoped kernel loop payload access")
    parser.add_argument("--sepolicy-analyze", type=Path,
                        help="Optional sepolicy-analyze executable for policy domain cross-checks")
    parser.add_argument("--adb-key", type=Path, help="Host adbkey.pub to authorize recovery ADB")
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--serial", help="Explicit ADB transport for read-only missing-library collection")
    parser.add_argument("--avbtool", help="AOSP avbtool.py path, defaults to AVBTOOL or PATH")
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.capture.resolve()):
        parser.error("Output must be outside the capture directory")
    if args.orangefox_image.resolve() == (args.output / "recovery_ramdisk.img").resolve():
        parser.error("OrangeFox input and output must have distinct paths")
    if args.kernel_build_report and not args.recovery_kernel:
        parser.error("--kernel-build-report requires --recovery-kernel")
    if args.recovery_vbmeta_template and not args.recovery_kernel:
        parser.error("--recovery-vbmeta-template requires --recovery-kernel")
    if args.recovery_kernel and args.recovery_kernel.resolve() == (args.output / "recovery.img").resolve():
        parser.error("Recovery kernel input and output must have distinct paths")
    if args.adb_key and not args.stock_permissive_policy:
        parser.error("--adb-key requires --stock-permissive-policy")
    # Reject the wrong source before collecting dependencies or writing outputs.
    source_data = args.orangefox_image.read_bytes()
    source_sha256 = hashlib.sha256(source_data).hexdigest()
    image = BootImage.parse(source_data)
    if image.kernel or image.version != 4 or not image.ramdisk:
        raise ValueError("OrangeFox must be a kernel-free header-v4 image with a ramdisk")
    files = read_recovery_ramdisk(image.ramdisk)
    validate_recovery_entrypoint(files)
    recovery_identity(files)
    del source_data, image
    recovery_kernel = None
    stock_recovery = None
    kernel_build = None
    if args.recovery_kernel:
        recovery_kernel = args.recovery_kernel.read_bytes()
        if len(recovery_kernel) < 64 or recovery_kernel[56:60] != b"ARMd":
            parser.error("--recovery-kernel is not an ARM64 Linux Image")
        stock_recovery = BootImage.parse((args.capture / "images/recovery.img").read_bytes())
        if stock_recovery.version != 4 or not stock_recovery.kernel or not stock_recovery.ramdisk:
            parser.error("Captured recovery.img is not the expected kernel-and-ramdisk header-v4 image")
        if args.kernel_build_report:
            kernel_build = json.loads(args.kernel_build_report.read_text(encoding="utf-8"))
            image_record = kernel_build.get("artifacts", {}).get("Image", {})
            image_sha256 = hashlib.sha256(recovery_kernel).hexdigest()
            if image_record.get("size") != len(recovery_kernel) or image_record.get("sha256") != image_sha256:
                parser.error("--recovery-kernel does not match the Image recorded by --kernel-build-report")
    cache = args.dependency_cache or args.output / "dependency-cache"
    stock, payload, report = collect_payload(
        args.capture, cache, args.adb, args.serial, args.crypto_dependencies,
        args.stock_permissive_policy, args.sepolicy_analyze)
    factory_vendor_files = {
        entry.name: entry
        for entry in entries(decompress(stock["recovery_vendor"].ramdisk))
    }
    recovery_payload_files = {
        entry.name: entry for entry in entries(decompress(payload))
    }
    context_files = {
        name: entry for name, entry in factory_vendor_files.items()
        if entry.is_file and name.endswith("_contexts")
    }
    selected_factory_files = {
        **context_files,
        **{name: factory_vendor_files[name] for name in RECOVERY_VENDOR_SUPPORT_FILES
           if name in factory_vendor_files},
    }
    missing_support_files = RECOVERY_VENDOR_SUPPORT_FILES - set(factory_vendor_files)
    if missing_support_files:
        raise ValueError("Captured recovery_vendor is missing required support files: "
                         + ", ".join(sorted(missing_support_files)))
    excluded_factory_files = {
        name: reason for name, reason in RECOVERY_VENDOR_CONFLICTING_INIT_FILES.items()
        if name in factory_vendor_files
    }
    merged_vendor_files = {**selected_factory_files, **recovery_payload_files}
    for name in excluded_factory_files:
        merged_vendor_files.pop(name, None)
    vendor_archive = write(merged_vendor_files.values())
    vendor_ramdisk_format = compression_format(stock["recovery_vendor"].ramdisk)
    vendor_ramdisk = compress(vendor_archive, vendor_ramdisk_format)
    images = {"recovery_vendor": stock["recovery_vendor"].repack(b"", vendor_ramdisk)}
    report["recovery_vendor_compression"] = vendor_ramdisk_format
    factory_regular_files = {
        name for name, entry in factory_vendor_files.items() if entry.is_file
    }
    omitted_factory_files = sorted(
        factory_regular_files - set(selected_factory_files) - set(recovery_payload_files))
    report["recovery_vendor_merge"] = {
        "factory_entry_count": len(factory_vendor_files),
        "payload_entry_count": len(recovery_payload_files),
        "merged_entry_count": sum(1 for _ in entries(vendor_archive)),
        "preserved_factory_entry_count": len(selected_factory_files),
        "retained_factory_files": sorted(selected_factory_files),
        "omitted_factory_files": omitted_factory_files,
        "overlaid_factory_entries": sorted(
            set(factory_vendor_files) & set(recovery_payload_files)),
        "excluded_factory_files": excluded_factory_files,
    }
    device_root = device_recovery_root()
    device_overlays = {
        "cetus-recovery-init-diagnostics": (device_root / "cetus-recovery-init-diagnostics", 0o644),
        "init.recovery.qcom.rc": (device_root / "init.recovery.qcom.rc", 0o750),
        "init.recovery.cetus.crypto.rc": (device_root / "init.recovery.cetus.crypto.rc", 0o750),
        "init.recovery.usb.rc": (device_root / "init.recovery.usb.rc", 0o750),
        "ueventd.qcom.rc": (device_root / "ueventd.qcom.rc", 0o644),
        "system/bin/cetus-log-capture": (device_root / "system/bin/cetus-log-capture", 0o755),
        "system/bin/cetus-module-load": (device_root / "system/bin/cetus-module-load", 0o755),
        "system/bin/cetus-runtime-unpack": (device_root / "system/bin/cetus-runtime-unpack", 0o755),
        "system/bin/cetus-adsp-init": (device_root / "system/bin/cetus-adsp-init", 0o755),
        "system/bin/cetus-hardware-state": (device_root / "system/bin/cetus-hardware-state", 0o755),
        "system/bin/cetus-recovery-start": (device_root / "system/bin/cetus-recovery-start", 0o755),
        "system/bin/cetus-debug-reboot": (device_root / "system/bin/cetus-debug-reboot", 0o755),
        "system/bin/cetus-usb-init": (device_root / "system/bin/cetus-usb-init", 0o755),
        "system/bin/cetus-aptouch": (device_root / "system/bin/cetus-aptouch", 0o755),
        "system/etc/recovery.fstab": (device_root.parent / "twrp.fstab", 0o644),
        "system/etc/twrp.flags": (device_root.parent / "twrp.flags", 0o644),
        "system/etc/vintf/manifest.xml": (device_root / "system/etc/vintf/manifest.xml", 0o644),
    }
    for destination, (source, permissions) in device_overlays.items():
        if not source.is_file():
            raise ValueError(f"Recovery device-tree overlay is missing {source}")
        files[destination] = Entry(destination, stat.S_IFREG | permissions, 0, 0,
                                    source.read_bytes())
    report["device_tree_overlays"] = sorted([
        *device_overlays,
    ])
    report["recovery_identity"] = install_recovery_identity(files)
    ramdisk_runtime_files = select_recovery_ramdisk_runtime_files(
        recovery_payload_files)
    required_runtime_files = {
        "cetus/bin/aptouch_daemon",
        "cetus/bin/linker64",
        "cetus/lib64/libc.so",
    }
    if args.crypto_dependencies:
        required_runtime_files.update({
            "cetus/crypto/bin/linker64",
            "vendor/lib64/hw/android.hardware.gatekeeper@1.0-impl-qti.so",
            "vendor/etc/gpfspath_oem_config.xml",
            "vendor/etc/vintf/manifest.xml",
            "vendor/etc/vintf/manifest/android.hardware.security.keymint-service-qti.xml",
        })
        required_runtime_files.update(
            f"cetus/crypto/bin/{PurePosixPath(name).name}"
            for name in CRYPTO_SERVICES)
    missing_runtime_files = required_runtime_files - set(ramdisk_runtime_files)
    if missing_runtime_files:
        raise ValueError("Recovery ramdisk payload is missing runtime files: "
                         + ", ".join(sorted(missing_runtime_files)))
    runtime_directories = {}
    for name in ramdisk_runtime_files:
        parent = PurePosixPath(name).parent
        while parent.as_posix() != ".":
            directory_name = parent.as_posix()
            if directory_name not in files and directory_name not in runtime_directories:
                runtime_directories[directory_name] = Entry(
                    directory_name, stat.S_IFDIR | 0o755, 0, 0, b"")
            parent = parent.parent
    files.update(runtime_directories)
    files.update(ramdisk_runtime_files)
    report["recovery_ramdisk_runtime_files"] = sorted(ramdisk_runtime_files)
    gate_recovery_adb_on_udc(files)
    if args.stock_permissive_policy:
        policy_entry, context_entries, selinux_report = collect_stock_recovery_selinux(
            stock["recovery_vendor"], args.stock_permissive_policy,
            args.sepolicy_analyze)
        selinux_report["recovery_ramdisk_path"] = install_recovery_policy(
            files, policy_entry)
        for context_entry in context_entries:
            matching_paths = [name for name in files
                              if PurePosixPath(name).name == context_entry.name]
            for destination in set([context_entry.name, *matching_paths]):
                current = files.get(destination)
                mode = current.mode if current else context_entry.mode
                uid = current.uid if current else context_entry.uid
                gid = current.gid if current else context_entry.gid
                files[destination] = Entry(destination, mode, uid, gid,
                                            context_entry.data)
        report["recovery_selinux"] = selinux_report
        if args.adb_key:
            key_data = args.adb_key.read_bytes()
            key_lines = [line for line in key_data.splitlines() if line.strip()]
            if b"\0" in key_data or len(key_lines) != 1:
                raise ValueError("ADB public key must contain exactly one non-empty key line")
            key_data = key_lines[0].strip() + b"\n"
            files["adb_keys"] = Entry("adb_keys", stat.S_IFREG | 0o644,
                                      0, 0, key_data)
            report["recovery_selinux"]["adb_key_sha256"] = hashlib.sha256(
                key_data).hexdigest()
    report["fbe_provider"] = validate_recovery_fbe_provider(files)
    if args.crypto_dependencies:
        report["crypto_runtime"]["fbe_provider"] = report["fbe_provider"]
        required = ("system/bin/keystore2", "init.recovery.cetus.crypto.rc",
                    "system/etc/ld.config.txt")
        for name in required:
            if name not in files or not files[name].is_file:
                raise ValueError(f"OrangeFox FBE ramdisk is missing {name}")
        for name in ("init.recovery.cetus.crypto.rc", "system/etc/ld.config.txt"):
            if files[name].data != (device_root / name).read_bytes():
                raise ValueError(f"OrangeFox crypto configuration differs from the device tree: {name}")
        if "prop.default" not in files:
            raise ValueError("OrangeFox FBE ramdisk is missing prop.default")
        properties = dict(line.split("=", 1) for line in files["prop.default"].data.decode().splitlines()
                          if "=" in line and not line.lstrip().startswith("#"))
        for name, expected in report["crypto_runtime"]["required_recovery_properties"].items():
            if properties.get(name) != expected:
                raise ValueError(f"Recovery property {name} differs from the captured key version")
        report["crypto_runtime"]["orangefox_fbe"] = "compiled FBE provider and key version properties verified"
    early_modules, report["early_modules"] = collect_early_modules(args.capture)
    files.update(early_modules)
    qcom_init = files.get("init.recovery.qcom.rc")
    device_init = device_root / "init.recovery.qcom.rc"
    if qcom_init is None or qcom_init.data != device_init.read_bytes():
        raise ValueError("OrangeFox module initialization differs from the device tree")
    usb_init = files.get("init.recovery.usb.rc")
    device_usb_init = device_root / "init.recovery.usb.rc"
    if usb_init is None:
        raise ValueError("OrangeFox ramdisk is missing the device USB initialization")
    if b"/sys/class/android_usb/android0" in usb_init.data:
        raise ValueError("OrangeFox USB initialization uses the unsupported legacy gadget interface")
    if usb_init.data != device_usb_init.read_bytes():
        raise ValueError("OrangeFox USB initialization differs from the device tree")
    report["usb_gadget"] = (
        "ConfigFS ADB starts after a physical UDC is selected and the none state is confirmed; "
        "Huawei factory USB mode is disabled"
    )
    files, compaction = compact_orangefox_resources(files)
    if compaction:
        report["orangefox_resource_compaction"] = compaction
    report["recovery_linkage"] = validate_recovery_linkage(files)
    runtime_inputs = files
    files, report["recovery_runtime_compression"] = compress_recovery_runtime(
        files, report["early_modules"]["usb_first_modules"], args.runtime_busybox)
    ramdisk, ramdisk_format, removed_resources = pack_orangefox_ramdisk(
        files, stock["recovery_ramdisk"].ramdisk)
    report["recovery_ramdisk_omitted_aosp_resources"] = removed_resources
    images["recovery_ramdisk"] = stock["recovery_ramdisk"].repack(b"", ramdisk)
    report["orangefox_source_sha256"] = source_sha256
    report["recovery_ramdisk_compression"] = ramdisk_format
    if recovery_kernel is not None:
        recovery_image_data = (args.capture / "images/recovery.img").read_bytes()
        images["recovery"] = stock_recovery.repack(recovery_kernel, stock_recovery.ramdisk)
        report["stock_image_sha256"]["recovery"] = hashlib.sha256(recovery_image_data).hexdigest()
        report["recovery_kernel"] = {
            "source": args.recovery_kernel.name,
            "size": len(recovery_kernel),
            "sha256": hashlib.sha256(recovery_kernel).hexdigest(),
            "kernel_release": kernel_build.get("kernel_release") if kernel_build else None,
            "variant": kernel_build.get("variant") if kernel_build else None,
            "build_report": args.kernel_build_report.name if args.kernel_build_report else None,
        }
    report["artifacts"] = {}
    report["avb"] = {}
    for partition, data in images.items():
        data, report["avb"][partition] = add_hash_footer(data, args.capture / "images" / (partition + ".img"),
                                                     partition, args.avbtool)
        images[partition] = data
        if len(data) != PARTITION_SIZES[partition]:
            raise ValueError(f"{partition} image does not match its full partition capacity")
        repacked = BootImage.parse(data)
        if partition == "recovery_ramdisk":
            packed_files = read_recovery_ramdisk(repacked.ramdisk)
            verify_packed_recovery_identity(packed_files, report["recovery_identity"])
            report["packed_identity_verified"] = True
            report["packed_runtime_verified"] = verify_packed_runtime(
                packed_files, runtime_inputs, report["recovery_runtime_compression"])
            if "recovery_selinux" in report:
                policy = report["recovery_selinux"]
                policy.update(check_recovery_policy_entries(
                    packed_files, policy["recovery_ramdisk_path"], policy["candidate_sha256"]))
        if repacked.signature:
            raise ValueError(f"Unexpected stale boot signature in {partition}")
        if partition in ("recovery_ramdisk", "recovery_vendor") and repacked.kernel:
            raise ValueError(f"Unexpected kernel in split {partition} image")
        if partition == "recovery" and not repacked.kernel:
            raise ValueError("Packaged recovery.img is missing its kernel")
        report["artifacts"][f"{partition}.img"] = {
            "size": len(data), "partition_capacity": PARTITION_SIZES[partition],
            "sha256": hashlib.sha256(data).hexdigest(), "kernel_size": len(repacked.kernel),
            "kernel_sha256": hashlib.sha256(repacked.kernel).hexdigest(),
            "ramdisk_size": len(repacked.ramdisk)}
    if args.recovery_vbmeta_template:
        factory_vbmeta = args.capture / "images/recovery_vbmeta.img"
        vbmeta_report = verify_recovery_vbmeta(
            args.recovery_vbmeta_template, factory_vbmeta, args.avbtool)
        images["recovery_vbmeta"] = args.recovery_vbmeta_template.read_bytes()
        report["artifacts"]["recovery_vbmeta.img"] = {
            **vbmeta_report,
            "partition_capacity": factory_vbmeta.stat().st_size,
        }
        report["avb"]["recovery_vbmeta"] = {
            "algorithm": "NONE",
            "flags": 3,
            "authentication": "unlocked recovery chain with factory descriptors",
            "chain_descriptors_match_factory": True,
        }
    report["state"] = "unsigned AVB hash images awaiting device validation"
    report["data_decryption"] = describe_data_decryption(
        recovery_payload_files, ramdisk_runtime_files)
    args.output.mkdir(parents=True, exist_ok=True)
    for partition, data in images.items():
        destination = args.output / f"{partition}.img"
        temporary = destination.with_suffix(".img.partial")
        temporary.write_bytes(data)
        temporary.replace(destination)
    destination = args.output / "recovery-build.json"
    temporary = destination.with_suffix(".json.partial")
    temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)
    print(json.dumps({"artifacts": report["artifacts"], "file_count": len(report["files"]),
                      "downloaded_dependencies": report["downloaded_dependencies"],
                      "state": report["state"]}, indent=2))


if __name__ == "__main__":
    main()
