#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Capture the Mate 50 factory recovery crypto runtime through an explicit ADB transport."""
import argparse
from collections import deque
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shlex

from collect_device import remote
from elf_file import ElfFile

CRYPTO_SERVICES = (
    "/vendor/bin/hw/android.hardware.keymaster@4.1-service-qti",
    "/vendor/bin/hw/android.hardware.security.keymint-service-qti",
    "/vendor/bin/hw/android.hardware.gatekeeper@1.0-service-qti",
    "/vendor/bin/qseecomd",
)
CRYPTO_ROOTS = CRYPTO_SERVICES + (
    "/vendor/lib64/hw/android.hardware.gatekeeper@1.0-impl-qti.so",
    # qseecomd pre-initializes RPMB and SSD via dlopen(..., RTLD_NOW).
    "/vendor/lib64/librpmb.so",
    "/vendor/lib64/libssd.so",
    "/system/bin/linker64",
)
LIBRARY_DIRECTORIES = (
    "/vendor/lib64", "/system/lib64", "/system/lib64/bootstrap",
    "/apex/com.android.vndk.v31/lib64", "/apex/com.android.runtime/lib64/bionic",
    "/apex/com.android.i18n/lib64",
)


def collect(capture, output, adb, serial):
    properties = json.loads((capture / "properties.json").read_text(encoding="utf-8"))
    expected = properties["ro.vendor.build.fingerprint"]

    def check_device():
        actual = remote(adb, serial, "getprop ro.vendor.build.fingerprint", root=True).decode().strip()
        if actual != expected:
            raise ValueError("Selected device vendor fingerprint differs from the capture")

    check_device()
    records = []
    queue = deque(CRYPTO_ROOTS)
    processed = set()
    while queue:
        name = queue.popleft()
        if name in processed or name == "ld-android.so":
            continue
        processed.add(name)
        if name.startswith("/"):
            candidates = [name]
        else:
            if Path(name).name != name or "\\" in name:
                raise ValueError(f"Unexpected DT_NEEDED path {name}")
            candidates = [f"{directory}/{name}" for directory in LIBRARY_DIRECTORIES]
        data = b""
        for candidate in candidates:
            quoted = shlex.quote(candidate)
            data = remote(adb, serial, f"if [ -f {quoted} ]; then cat {quoted}; fi", root=True)
            if data:
                break
        if not data:
            raise ValueError(f"Factory crypto dependency is missing: {name}")
        elf = ElfFile(data)
        if elf.bits != 64 or elf.machine != 183:
            raise ValueError(f"Expected ARM64 ELF at {candidate}")
        needed = elf.needed_libraries()
        destination = output / candidate.lstrip("/")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".partial")
        temporary.write_bytes(data)
        temporary.replace(destination)
        queue.extend(needed)
        records.append({"path": candidate, "bytes": len(data),
                        "sha256": hashlib.sha256(data).hexdigest(), "needed": needed})
    check_device()
    report = {"captured_at": datetime.now(timezone.utc).isoformat(), "serial": serial,
              "vendor_fingerprint": expected, "services": list(CRYPTO_SERVICES),
              "roots": list(CRYPTO_ROOTS), "files": records, "missing": [],
              "dynamic_hal_modules": ["android.hardware.gatekeeper@1.0-impl-qti.so"],
              "device_decryption": "pending"}
    destination = output / "dependencies.json"
    temporary = destination.with_suffix(".json.partial")
    temporary.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    temporary.replace(destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--adb", default="adb")
    parser.add_argument("--serial", required=True)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.capture.resolve()):
        parser.error("Output must be outside the capture directory")
    report = collect(args.capture, args.output, args.adb, args.serial)
    print(json.dumps({"files": len(report["files"]),
                      "bytes": sum(item["bytes"] for item in report["files"]),
                      "vendor_fingerprint": report["vendor_fingerprint"]}, indent=2))


if __name__ == "__main__":
    main()
