#!/usr/bin/env python3
"""Collect Huawei Mate 50 porting inputs over an explicitly selected ADB transport."""
import argparse
import base64
import binascii
import hashlib
import json
import shlex
import shutil
import subprocess
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

# Resolve the active root provider from Android PATH, including BakaSU.
ROOT_EXECUTABLE = "su"

BOOT_PARTITIONS = (
    "boot", "ramdisk", "vendor_boot", "dtbo", "recovery", "recovery_ramdisk",
    "recovery_vendor", "erecovery", "erecovery_ramdisk", "erecovery_vendor",
    "vbmeta", "vbmeta_system", "vbmeta_vendor", "vbmeta_odm", "vbmeta_cust",
    "vbmeta_hw_product", "recovery_vbmeta", "erecovery_vbmeta", "vendor_dlkm",
)

INVENTORY = r"""
set -u
printf '\n[identity]\n'
id
uname -a
cat /proc/version
cat /proc/cmdline
cat /proc/bootconfig 2>/dev/null
printf '\n[partitions]\n'
for p in /dev/block/by-name/*; do
    [ -e "$p" ] || continue
    b=$(readlink -f "$p")
    size=$(blockdev --getsize64 "$p" 2>/dev/null)
    printf '%s|%s|%s\n' "${p##*/}" "$b" "$size"
done
printf '\n[mounts]\n'
cat /proc/mounts
printf '\n[device-tree]\n'
for f in /proc/device-tree/model /proc/device-tree/compatible; do
    printf '%s=' "$f"
    tr '\000' ' ' < "$f" 2>/dev/null
    printf '\n'
done
printf '\n[modules]\n'
cat /proc/modules
printf '\n[module-files]\n'
find /vendor/lib/modules /vendor_dlkm/lib/modules -type f 2>/dev/null
printf '\n[display]\n'
wm size
wm density
printf '\n[input]\n'
cat /proc/bus/input/devices
printf '\n[selinux]\n'
getenforce
printf '\n[tools]\n'
command -v lpdump
command -v magiskboot
command -v magisk
printf '\n[super-metadata]\n'
lpdump /dev/block/by-name/super 2>&1
printf '\n[magisk-modules]\n'
for p in /data/adb/modules/*/module.prop; do
    [ -f "$p" ] || continue
    cat "$p"
done
"""


def remote(adb, serial, command, root=False, timeout=60):
    """Keep remote status and stderr while preserving binary stdout on Windows.

    Invalid base64 raises CalledProcessError with raw stdout and stderr. A zero
    transport status becomes synthetic status 1 with a chained diagnostic.
    """
    if root:
        command = ROOT_EXECUTABLE + " -c " + shlex.quote(command)
    # Windows adb shell converts LF to CRLF even with -T. Encode stdout on the
    # device, then decode locally. pipefail retains the producer's exit status.
    command = "set -o pipefail; (\n" + command + "\n) | base64"
    arguments = [adb, "-s", serial, "shell", "-T", command]
    result = subprocess.run(arguments, capture_output=True, timeout=timeout, check=False)
    try:
        output = base64.b64decode(b"".join(result.stdout.split()), validate=True)
    except binascii.Error as error:
        failure = subprocess.CalledProcessError(
            result.returncode or 1, arguments, output=result.stdout, stderr=result.stderr)
        if not result.returncode:
            raise failure from ValueError(
                "ADB transport returned status 0 but stdout is invalid base64. "
                "Reporting synthetic failure status 1.")
        raise failure from error
    if result.returncode:
        raise subprocess.CalledProcessError(result.returncode, arguments,
                                            output=output, stderr=result.stderr)
    return output


def stream_remote(adb, serial, command, sink, *, root=False, timeout=600,
                  expected_size=None, port=None):
    """Send decoded stdout to a synchronous sink(bytes) callback in bounded chunks.

    The sink consumes each nonempty chunk completely and its return is ignored.
    Return CompletedProcess with stdout=None and captured stderr. Nonzero remote
    status raises CalledProcessError with the actual status, command and stderr.
    TimeoutExpired also retains stderr. Malformed output and size mismatches
    raise RuntimeError. The sink may have received a prefix before any failure.
    """
    if root:
        command = ROOT_EXECUTABLE + ' -c ' + shlex.quote(command)
    command = 'set -o pipefail; (\n' + command + '\n) | base64'
    if port is not None and (type(port) is not int or not 1 <= port <= 65535):
        raise ValueError("ADB server port must be between 1 and 65535")
    arguments = [adb]
    if port is not None:
        arguments.extend(['-P', str(port)])
    arguments.extend(['-s', serial, 'shell', '-T', command])
    received = 0
    # A file drains stderr independently of stdout without a second pipe reader.
    with tempfile.TemporaryFile() as errors:
        with subprocess.Popen(arguments, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=errors, bufsize=0) as process:
            timed_out = threading.Event()

            def expire():
                if process.poll() is None:
                    timed_out.set()
                    try:
                        process.kill()
                    except OSError:
                        pass

            watchdog = threading.Timer(timeout, expire)
            watchdog.daemon = True
            watchdog.start()
            pending = b''
            padded = False
            decoding_error = None
            try:
                while chunk := process.stdout.read(64 * 1024):
                    # Drain malformed output to retain the remote status and stderr.
                    if decoding_error is not None:
                        continue
                    chunk = b''.join(chunk.split())
                    if not chunk:
                        continue
                    try:
                        if padded:
                            raise binascii.Error('Data after base64 padding')
                        pending += chunk
                        length = len(pending) // 4 * 4
                        encoded, pending = pending[:length], pending[length:]
                        decoded = base64.b64decode(encoded, validate=True)
                        padded = b'=' in encoded
                    except binascii.Error as error:
                        decoding_error = error
                        continue
                    received += len(decoded)
                    # Keep excess data out of the sink while draining for the exit status.
                    if decoded and (expected_size is None or received <= expected_size):
                        sink(decoded)
                if pending and decoding_error is None:
                    decoding_error = binascii.Error('Incomplete base64 quartet')
                process.wait()
            finally:
                watchdog.cancel()
                watchdog.join()
                if process.poll() is None:
                    process.kill()
                process.wait()
            errors.seek(0)
            stderr = errors.read()
            if timed_out.is_set():
                raise subprocess.TimeoutExpired(arguments, timeout, stderr=stderr)
            if process.returncode:
                raise subprocess.CalledProcessError(
                    process.returncode, arguments, stderr=stderr) from decoding_error
            if decoding_error is not None:
                raise RuntimeError(
                    'ADB stream returned invalid or truncated base64: '
                    + stderr.decode(errors='replace')) from decoding_error
    if expected_size is not None and received != expected_size:
        raise RuntimeError(f'ADB stream size mismatch: {received} != {expected_size}')
    return subprocess.CompletedProcess(arguments, process.returncode, stderr=stderr)


def download(adb, serial, command, destination, expected_size=None, *, timeout=600):
    """Stream base64 stdout into a partial file before replacing the destination."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + '.partial')
    try:
        with temporary.open('wb') as output:
            try:
                stream_remote(adb, serial, command, output.write, root=True,
                              timeout=timeout, expected_size=expected_size)
            except subprocess.CalledProcessError as error:
                raise RuntimeError(
                    f'ADB download failed with exit status {error.returncode}: '
                    + error.stderr.decode(errors='replace')) from error
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--metadata-only', action='store_true')
    args = parser.parse_args()
    adb = shutil.which('adb')
    if not adb:
        parser.error('adb is required on PATH')
    props_text = remote(adb, args.serial, 'getprop').decode(errors='replace')
    props = {}
    for line in props_text.splitlines():
        if line.startswith('[') and ']: [' in line:
            key, value = line[1:-1].split(']: [', 1)
            props[key] = value
    product = props.get('ro.product.device', '').lower()
    fingerprint = props.get('ro.build.fingerprint', '').lower()
    if (product not in ('hwcet', 'cetus') or props.get('ro.board.platform') != 'taro'
            or not any(marker in fingerprint for marker in ('hwcet', 'cetus'))):
        parser.error('Selected transport must identify as Huawei Mate 50 (cetus/HWCET) on taro')
    root_id = remote(adb, args.serial, 'id', root=True).decode(errors='replace')
    if 'uid=0(' not in root_id:
        parser.error('Root access is required')
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output / 'getprop.txt').write_text(props_text, encoding='utf-8')
    (output / 'properties.json').write_text(json.dumps(props, indent=2) + '\n', encoding='utf-8')
    inventory = remote(adb, args.serial, INVENTORY, root=True, timeout=120).decode(errors='replace')
    (output / 'inventory.txt').write_text(inventory, encoding='utf-8')
    partitions = {}
    section = inventory.split('[partitions]\n', 1)[1].split('\n[mounts]', 1)[0]
    for line in section.splitlines():
        fields = line.split('|')
        if len(fields) == 3 and fields[2].isdigit():
            partitions[fields[0]] = {'path': fields[1], 'size': int(fields[2])}
    (output / 'partitions.json').write_text(json.dumps(partitions, indent=2) + '\n', encoding='utf-8')
    for name, command in {
        'kernel.config': 'zcat /proc/config.gz',
        'dmesg.txt': 'dmesg',
        'lshal.txt': 'lshal',
        'services.txt': 'service list',
        'dumpsys-display.txt': 'dumpsys display',
        'dumpsys-usb.txt': 'dumpsys usb',
        'fstab.qcom': 'cat /vendor/etc/fstab.qcom',
        'recovery.fstab': 'cat /vendor/etc/recovery.fstab',
    }.items():
        try:
            (output / name).write_bytes(remote(adb, args.serial, command, root=True, timeout=120))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            print(f'{name}: {error}', flush=True)
    download(adb, args.serial, 'cat /sys/firmware/fdt', output / 'live.dtb')
    if not args.metadata_only:
        for name in BOOT_PARTITIONS:
            if name not in partitions:
                continue
            destination = output / 'images' / f'{name}.img'
            if destination.exists() and destination.stat().st_size == partitions[name]['size']:
                continue
            print(f'Reading {name} ({partitions[name]["size"]} bytes)', flush=True)
            download(adb, args.serial, 'cat ' + shlex.quote('/dev/block/by-name/' + name),
                     destination, expected_size=partitions[name]['size'])
        download(adb, args.serial,
                 'tar -cf - /vendor/etc /odm/etc /vendor_dlkm/lib/modules '
                 '/system/etc/vintf /system/etc/selinux 2>/dev/null',
                 output / 'vendor-configs.tar', timeout=3600)
    hashes = {}
    for path in sorted(output.rglob('*')):
        if path.is_file() and path.name != 'capture.json':
            with path.open('rb') as handle:
                hashes[path.relative_to(output).as_posix()] = {
                    'sha256': hashlib.file_digest(handle, 'sha256').hexdigest(),
                    'size': path.stat().st_size,
                }
    summary = {
        'captured_utc': datetime.now(timezone.utc).isoformat(),
        'serial': args.serial,
        'model': 'Huawei Mate 50',
        'variant': props.get('ro.build.display.id'),
        'hardware_device': props.get('ro.product.device'),
        'board_platform': props.get('ro.board.platform'),
        'files': hashes,
    }
    (output / 'capture.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(f'Captured {len(hashes)} files in {output}', flush=True)


if __name__ == '__main__':
    main()
