#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Regressions for recovery ELF dynamic imports and library exports."""
import struct
import unittest

from elf_file import DynamicSymbol, ElfFile


DRAW_RECT = "_Z12gr_draw_rectiiiii"
ENCODINGS = ((32, "<"), (32, ">"), (64, "<"), (64, ">"))


def make_elf(bits=64, endian="<", *, dynamic_symbols=(), static_symbols=(),
             needed=(), padding=0):
    """Build section-based fixtures from name/value/info/other/index tuples."""
    symbol_format = "IBBHQQ" if bits == 64 else "IIIBBH"
    dynamic_format = "qQ" if bits == 64 else "iI"
    section_format = "IIQQQQIIQQ" if bits == 64 else "IIIIIIIIII"
    header_format = "HHIQQQIHHHHHH" if bits == 64 else "HHIIIIIHHHHHH"
    header_size = 64 if bits == 64 else 52
    section_size = struct.calcsize(endian + section_format)
    symbol_size = struct.calcsize(endian + symbol_format) + padding
    sections = [("", 0, b"", 0, 0)]
    for kind, names, symbols in (
        (11, (".dynstr", ".dynsym"), dynamic_symbols),
        (2, (".strtab", ".symtab"), static_symbols),
    ):
        if symbols is None:
            continue
        strings = bytearray(b"\0")
        payload = bytearray()
        for name, value, info, other, index in [("", 0, 0, 0, 0), *symbols]:
            name_offset = len(strings) if name else 0
            if name:
                strings.extend(name.encode() + b"\0")
            values = ((name_offset, info, other, index, value, 0) if bits == 64
                      else (name_offset, value, 0, info, other, index))
            payload.extend(struct.pack(endian + symbol_format, *values))
            payload.extend(b"\xa5" * padding)
        dynamic_offsets = []
        if kind == 11:
            for name in needed:
                dynamic_offsets.append(len(strings))
                strings.extend(name.encode() + b"\0")
        string_index = len(sections)
        sections.append((names[0], 3, bytes(strings), 0, 0))
        sections.append((names[1], kind, bytes(payload), string_index, symbol_size))
        if kind == 11:
            dynamic = b"".join(struct.pack(endian + dynamic_format, tag, value)
                               for tag, value in [(1, n) for n in dynamic_offsets] + [(0, 0)])
            sections.append((".dynamic", 6, dynamic, string_index,
                             struct.calcsize(endian + dynamic_format)))
    section_names = b"\0" + b"".join(s[0].encode() + b"\0" for s in sections[1:])
    section_names += b".shstrtab\0"
    sections.append((".shstrtab", 3, section_names, 0, 0))
    data = bytearray(header_size)
    records = []
    for name, kind, payload, link, entry_size in sections:
        name_offset = section_names.index(name.encode() + b"\0") if name else 0
        records.append((name_offset, kind, 0, 0, len(data), len(payload),
                        link, 0, 1, entry_size))
        data.extend(payload)
    section_offset = len(data)
    for record in records:
        data.extend(struct.pack(endian + section_format, *record))
    data[:7] = b"\x7fELF" + bytes((2 if bits == 64 else 1, 1 if endian == "<" else 2, 1))
    struct.pack_into(endian + header_format, data, 16, 3, 183, 1, 0, 0,
                     section_offset, 0, header_size, 0, 0, section_size,
                     len(sections), len(sections) - 1)
    return bytes(data)


def change_section(data, name, **fields):
    elf = ElfFile(data)
    index = next(i for i, section in enumerate(elf.sections) if section.name == name)
    table_offset = elf.unpack("Q" if elf.bits == 64 else "I", 40 if elf.bits == 64 else 32)[0]
    section_format = "IIQQQQIIQQ" if elf.bits == 64 else "IIIIIIIIII"
    header_offset = table_offset + index * struct.calcsize(elf.endian + section_format)
    record = list(elf.unpack(section_format, header_offset))
    for field, value in fields.items():
        record[{"offset": 4, "size": 5, "link": 6, "entry_size": 9}[field]] = value
    result = bytearray(data)
    struct.pack_into(elf.endian + section_format, result, header_offset, *record)
    return bytes(result)


class DynamicSymbolTests(unittest.TestCase):
    def test_fields_across_encodings_and_padded_entries(self):
        for bits, endian in ENCODINGS:
            for padding in (0, 8):
                with self.subTest(bits=bits, endian=endian, padding=padding):
                    value = 0x123456789abcdef0 if bits == 64 else 0x89abcdef
                    data = make_elf(bits, endian, padding=padding, dynamic_symbols=[
                        (DRAW_RECT, value, 0x12, 0xfc, 1),
                        ("strong_missing", 0, 0x11, 1, 0),
                        ("weak_missing", 0, 0x22, 2, 0),
                        ("local_absolute", 3, 0x01, 0xff, 0xfff1),
                    ])
                    self.assertEqual(list(ElfFile(data).dynamic_symbols()), [
                        DynamicSymbol("", 0, 0, 0, 0),
                        DynamicSymbol(DRAW_RECT, value, 1, 1, 0),
                        DynamicSymbol("strong_missing", 0, 0, 1, 1),
                        DynamicSymbol("weak_missing", 0, 0, 2, 2),
                        DynamicSymbol("local_absolute", 3, 0xfff1, 0, 3),
                    ])

    def test_missing_recovery_export_even_when_present_in_static_symbols(self):
        recovery = ElfFile(make_elf(dynamic_symbols=[
            (DRAW_RECT, 0, 0x12, 0, 0), ("optional_hook", 0, 0x22, 0, 0),
        ]))
        old_library = ElfFile(make_elf(static_symbols=[(DRAW_RECT, 0x1234, 0x12, 0, 1)]))
        required = {s.name for s in recovery.dynamic_symbols()
                    if s.section_index == 0 and s.binding == 1}
        exported = {s.name for s in old_library.dynamic_symbols()
                    if s.section_index != 0 and s.binding in (1, 2) and s.visibility in (0, 3)}
        self.assertEqual(required - exported, {DRAW_RECT})
        self.assertEqual(list(old_library.symbols()), [("", 0, 0), (DRAW_RECT, 0x1234, 1)])
        fixed_library = ElfFile(make_elf(dynamic_symbols=[(DRAW_RECT, 0x1234, 0x12, 0, 1)]))
        self.assertIn(DynamicSymbol(DRAW_RECT, 0x1234, 1, 1, 0),
                      list(fixed_library.dynamic_symbols()))

    def test_section_kind_and_existing_apis(self):
        for bits, endian in ENCODINGS:
            with self.subTest(bits=bits, endian=endian):
                data = make_elf(bits, endian, dynamic_symbols=[(DRAW_RECT, 16, 0x12, 0, 1)],
                                static_symbols=[("__crc_test", 32, 0x11, 0, 0xfff1)],
                                needed=["libminuitwrp.so", "libc.so"])
                data = data.replace(b".dynsym\0", b".export\0").replace(b".symtab\0", b".dynsym\0")
                elf = ElfFile(data)
                self.assertEqual(list(elf.dynamic_symbols()), [
                    DynamicSymbol("", 0, 0, 0, 0), DynamicSymbol(DRAW_RECT, 16, 1, 1, 0),
                ])
                self.assertEqual(list(elf.symbols()), [("", 0, 0), ("__crc_test", 32, 0xfff1)])
                self.assertEqual(elf.needed_libraries(), ["libminuitwrp.so", "libc.so"])
                self.assertEqual(elf.section_data("absent"), b"")

    def test_absent_and_empty_dynamic_tables(self):
        self.assertEqual(list(ElfFile(make_elf(dynamic_symbols=None)).dynamic_symbols()), [])
        data = change_section(make_elf(), ".dynsym", size=0)
        self.assertEqual(list(ElfFile(data).dynamic_symbols()), [])

    def test_invalid_table_metadata(self):
        for bits, endian in ENCODINGS:
            data = make_elf(bits, endian, dynamic_symbols=[(DRAW_RECT, 1, 0x12, 0, 1)])
            elf = ElfFile(data)
            symbol_table = elf.by_name[".dynsym"]
            for fields in (
                {"link": len(elf.sections)},
                {"entry_size": 0},
                {"entry_size": symbol_table.entry_size - 1},
                {"size": symbol_table.size - 1},
                {"offset": len(data)},
                {"size": len(data)},
            ):
                with self.subTest(bits=bits, endian=endian, fields=fields):
                    with self.assertRaises(ValueError):
                        list(ElfFile(change_section(data, ".dynsym", **fields)).dynamic_symbols())
            with self.subTest(bits=bits, endian=endian, truncated_headers=True):
                with self.assertRaises(ValueError):
                    ElfFile(data[:-1])

    def test_symbol_string_boundaries(self):
        for bits, endian in ENCODINGS:
            data = make_elf(bits, endian, dynamic_symbols=[(DRAW_RECT, 1, 0x12, 0, 1)])
            elf = ElfFile(data)
            strings = elf.by_name[".dynstr"]
            symbol_table = elf.by_name[".dynsym"]
            for name_offset in (strings.size, 0xffffffff):
                with self.subTest(bits=bits, endian=endian, name_offset=name_offset):
                    invalid = bytearray(data)
                    struct.pack_into(endian + "I", invalid,
                                     symbol_table.offset + symbol_table.entry_size, name_offset)
                    with self.assertRaisesRegex(ValueError, "Invalid ELF string offset"):
                        list(ElfFile(invalid).dynamic_symbols())
            with self.subTest(bits=bits, endian=endian, terminator_outside_section=True):
                invalid = change_section(data, ".dynstr", size=strings.size - 1)
                with self.assertRaisesRegex(ValueError, "Unterminated ELF string"):
                    list(ElfFile(invalid).dynamic_symbols())


if __name__ == "__main__":
    unittest.main()
