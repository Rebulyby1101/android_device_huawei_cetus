#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the executable, mount guard and dynamic FBE exports, not just strings."""
import hashlib
import stat
import struct
import unittest

from cpio_archive import Entry
from prepare_recovery import validate_recovery_fbe_provider as identify
from test_elf_file import make_elf


EXE = "system/bin/recovery"
LIB = "system/lib64/libfscrypttwrp.so"
GUARD = "cetus-recovery-init-diagnostics"
NAMES = (
    "Decrypt_DE", "Decrypt_User", "_Z34fscrypt_initialize_systemwide_keysv",
    "_Z23fscrypt_unlock_user_keyjiRKNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEE",
    "_Z28fscrypt_prepare_user_storageRKNSt3__112basic_stringIcNS_11char_traitsIcEENS_9allocatorIcEEEEjii",
)
EXPORTS = [(name, 0x314, 0x12, 0, 1) for name in NAMES]
COMMON = (b"/cetus-recovery-init-diagnostics", b"Cetus stock FBE user decryption pending; keeping /data locked")
TWRP = (b"ro.twrp.boot", b"ro.twrp.version", b"Cetus TeamWin: factory FBE pending; /data remains locked") + COMMON
FOX = (b"ro.orangefox.version", b"R12.1", b"Cetus stock FBE decryption pending; /data remains encrypted and locked") + COMMON


def entry(path, data, mode=stat.S_IFREG | 0o755):
    return Entry(path, mode, 0, 0, data)


def fixture(markers=FOX, symbols=EXPORTS, **kwargs):
    elf = make_elf(dynamic_symbols=symbols, **kwargs)
    return {EXE: entry(EXE, elf + b"\0".join(markers) + b"\0"), GUARD: entry(GUARD, b"active\n")}


class RecoveryProviderTests(unittest.TestCase):
    def test_rejects_teamwin_even_with_library_or_compiled_guards(self):
        library = entry(LIB, make_elf(dynamic_symbols=EXPORTS))
        for files in ({}, fixture(TWRP), fixture(TWRP[:2], (), needed=["libfscrypttwrp.so"])):
            files[LIB] = library
            with self.assertRaisesRegex(ValueError, "OrangeFox"):
                identify(files)

    def test_orangefox_integrated_providers(self):
        for markers in (FOX, (b"ro.orangefox.release.version",) + FOX[1:]):
            files = fixture(markers)
            self.assertEqual(identify(files), {"implementation": "orangefox-integrated-vold",
                                               "path": EXE, "defined_symbols": sorted(NAMES),
                                               "sha256": hashlib.sha256(files[EXE].data).hexdigest()})

    def test_each_compiled_guard_and_version_is_required(self):
        for missing in FOX:
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                identify(fixture(tuple(item for item in FOX if item != missing)))

    def test_integrated_build_requires_packaged_runtime_guard(self):
        for marker in (None, entry(GUARD, b""), entry(GUARD, b"/tmp", stat.S_IFLNK | 0o777)):
            files = fixture()
            files[GUARD] = marker
            with self.subTest(guard=marker), self.assertRaisesRegex(ValueError, "runtime guard"):
                identify(files)

    def test_unused_legacy_library_cannot_hide_incomplete_integrated_guard(self):
        files = fixture(FOX[:2])
        files[LIB] = entry(LIB, make_elf())
        with self.assertRaisesRegex(ValueError, "compiled Cetus FBE guards"):
            identify(files)

    def test_strings_without_valid_elf_are_not_proof(self):
        files = fixture()
        files[EXE] = entry(EXE, b"\0".join(FOX + tuple(n.encode() for n in NAMES)))
        with self.assertRaisesRegex(ValueError, "ELF"):
            identify(files)

    def test_wrong_architecture_rejected(self):
        x86 = fixture()
        data = bytearray(x86[EXE].data)
        struct.pack_into("<H", data, 18, 62)
        x86[EXE] = entry(EXE, bytes(data))
        for files in (x86, fixture(bits=32), fixture(endian=">")):
            with self.assertRaisesRegex(ValueError, "ARM64"):
                identify(files)

    def test_each_export_is_required_even_when_present_in_static_table(self):
        for missing in EXPORTS:
            others = [row for row in EXPORTS if row != missing]
            with self.subTest(symbol=missing[0]), self.assertRaisesRegex(ValueError, missing[0]):
                identify(fixture(symbols=others, static_symbols=[missing]))

    def test_undefined_local_weak_hidden_internal_and_invalid_sections_rejected(self):
        for info, visibility, idx in ((0x12, 0, 0), (2, 0, 1), (0x22, 0, 1),
                                      (0x12, 2, 1), (0x12, 1, 1), (0x12, 0, 65535)):
            symbols = [("Decrypt_DE", 0, info, visibility, idx), *EXPORTS[1:]]
            with self.subTest(info=info, visibility=visibility, idx=idx), self.assertRaisesRegex(ValueError, "Decrypt_DE"):
                identify(fixture(symbols=symbols))

    def test_protected_global_export_is_visible(self):
        symbols = [("Decrypt_DE", 0x310, 0x12, 3, 1), *EXPORTS[1:]]
        self.assertIn("Decrypt_DE", identify(fixture(symbols=symbols))["defined_symbols"])


if __name__ == "__main__":
    unittest.main()
