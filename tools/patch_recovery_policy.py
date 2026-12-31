#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Generate a factory recovery policy with scoped permissive, loop and init-log fixes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

POLICY_MAGIC = 0xF97CFF8C
POLICY_VERSION = 30
POLICY_NAME = b"SE Linux"
MAP_SIZE = 64
DOMAIN_ATTRIBUTE = "domain"
REQUIRED_DOMAINS = {"recovery", "hal_tp_default", "init", "adbd", "kernel"}
AVTAB_ALLOWED = 0x0001
AVTAB_XPERMS = 0x0700
LOOP_ALLOW_RULES = (("kernel", "recovery", "fd", "use"),
                    ("kernel", "tmpfs", "file", "read write"))
# Enforcing init creates, writes, appends to and locks its tmpfs stage log in recovery.
INIT_LOG_ALLOW_RULES = (("init", "tmpfs", "file", "create write append lock"),)
RECOVERY_ALLOW_RULES = LOOP_ALLOW_RULES + INIT_LOG_ALLOW_RULES
TARGET_PERMISSIVE_DOMAINS = {"recovery"}
AUDITED_FACTORY_POLICY_SHA256 = "f1d91da266d142e655202d1f1cc570489fae111006fcdf51ff251b3130660175"


class PolicyFormatError(ValueError):
    """The input is not a supported, well-formed binary policy."""


class Cursor:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def take(self, size):
        if size < 0 or self.offset + size > len(self.data):
            raise PolicyFormatError("Truncated binary policy")
        value = self.data[self.offset:self.offset + size]
        self.offset += size
        return value

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def u32s(self, count):
        if count > len(self.data) // 4:
            raise PolicyFormatError("Invalid binary policy count")
        return struct.unpack("<" + "I" * count, self.take(4 * count))

    def name(self, size):
        if size == 0 or size > len(self.data) - self.offset:
            raise PolicyFormatError("Invalid binary policy name length")
        value = self.take(size)
        if b"\0" in value:
            raise PolicyFormatError("NUL in binary policy name")
        try:
            return value.decode("ascii")
        except UnicodeDecodeError as error:
            raise PolicyFormatError("Non-ASCII binary policy name") from error

    def ebitmap(self):
        mapsize, highbit, count = self.u32s(3)
        if (mapsize != MAP_SIZE or highbit % MAP_SIZE
                or count > highbit // MAP_SIZE
                or (highbit == 0) != (count == 0)):
            raise PolicyFormatError("Invalid SELinux bitmap header")
        previous_start = -MAP_SIZE
        bits = set()
        for index in range(count):
            start = self.u32()
            map_value = struct.unpack("<Q", self.take(8))[0]
            if (start % MAP_SIZE or start <= previous_start or not map_value
                    or start + MAP_SIZE > highbit
                    or (index == count - 1 and start + MAP_SIZE != highbit)):
                raise PolicyFormatError("Invalid SELinux bitmap node")
            previous_start = start
            bits.update(start + bit for bit in range(MAP_SIZE)
                        if map_value & (1 << bit))
        return bits


def _read_permissions(cursor, count):
    permissions = {}
    values = set()
    for _ in range(count):
        name_length, value = cursor.u32s(2)
        name = cursor.name(name_length)
        if not 1 <= value <= 32 or value in values or name in permissions:
            raise PolicyFormatError("Invalid or duplicate SELinux permission")
        permissions[name] = value
        values.add(value)
    return permissions


def _read_common_table(cursor, count):
    commons = {}
    for _ in range(count):
        name_length, _value, _permission_primaries, permission_count = cursor.u32s(4)
        name = cursor.name(name_length)
        if name in commons:
            raise PolicyFormatError("Duplicate common symbol name")
        commons[name] = _read_permissions(cursor, permission_count)
    return commons


def _skip_constraint_list(cursor, count, policy_version):
    for _ in range(count):
        _permissions, expression_count = cursor.u32s(2)
        for _ in range(expression_count):
            expression_type, _attribute, _operator = cursor.u32s(3)
            if expression_type == 5:  # CEXPR_NAMES
                cursor.ebitmap()
                if policy_version >= 29:
                    cursor.ebitmap()
                    cursor.ebitmap()
                    cursor.u32()  # type_set flags


def _read_class_table(cursor, count, policy_version, commons):
    classes = {}
    for _ in range(count):
        (name_length, common_length, value, _permission_primaries,
         permission_count, constraint_count) = cursor.u32s(6)
        name = cursor.name(name_length)
        permissions = {}
        if common_length:
            common_name = cursor.name(common_length)
            if common_name not in commons:
                raise PolicyFormatError("Unknown common permission table")
            permissions.update(commons[common_name])
        own_permissions = _read_permissions(cursor, permission_count)
        if (name in classes or value == 0 or permissions.keys() & own_permissions.keys()
                or set(permissions.values()) & set(own_permissions.values())):
            raise PolicyFormatError("Invalid class permission table")
        permissions.update(own_permissions)
        classes[name] = {"value": value, "permissions": permissions}
        _skip_constraint_list(cursor, constraint_count, policy_version)
        if policy_version >= 19:
            validatetrans_count = cursor.u32()
            _skip_constraint_list(cursor, validatetrans_count, policy_version)
        if policy_version >= 27:
            cursor.u32s(3)  # default user, role, and range
        if policy_version >= 28:
            cursor.u32()  # default type
    return classes


def _skip_role_table(cursor, count, policy_version):
    for _ in range(count):
        name_length, _value, _bounds = cursor.u32s(3)
        cursor.name(name_length)
        cursor.ebitmap()  # role dominance
        cursor.ebitmap()  # role type membership


def _skip_remaining_symbols(cursor):
    # Kernel policy version 30 serializes MLS user fields in either MLS mode.
    _primaries, count = cursor.u32s(2)  # users
    for _ in range(count):
        name_length, _value, _bounds = cursor.u32s(3)
        cursor.name(name_length)
        cursor.ebitmap()  # roles
        levels = cursor.u32()
        if levels not in (1, 2):
            raise PolicyFormatError("Invalid MLS user range")
        cursor.u32s(levels)  # low/high sensitivities
        for _ in range(levels):
            cursor.ebitmap()  # low/high categories
        cursor.u32()  # default sensitivity
        cursor.ebitmap()  # default categories

    _primaries, count = cursor.u32s(2)  # booleans
    for _ in range(count):
        _value, state, name_length = cursor.u32s(3)
        if state not in (0, 1):
            raise PolicyFormatError("Invalid policy boolean state")
        cursor.name(name_length)

    _primaries, count = cursor.u32s(2)  # sensitivities
    for _ in range(count):
        name_length, _is_alias = cursor.u32s(2)
        cursor.name(name_length)
        cursor.u32()  # sensitivity
        cursor.ebitmap()  # categories

    _primaries, count = cursor.u32s(2)  # categories
    for _ in range(count):
        name_length, _value, _is_alias = cursor.u32s(3)
        cursor.name(name_length)


def _required_loop_rules(classes, type_values):
    """Describe kernel loop access and init logging using the existing layout fields."""
    rules = []
    for source, target, class_name, permission in RECOVERY_ALLOW_RULES:
        object_class = classes.get(class_name)
        permissions = permission.split()
        if (object_class is None
                or any(name not in object_class["permissions"] for name in permissions)
                or source not in type_values or target not in type_values):
            raise PolicyFormatError("Policy lacks types or permissions for required recovery access")
        key = (type_values[source], type_values[target],
               object_class["value"], AVTAB_ALLOWED)
        if any(value > 0xffff for value in key):
            raise PolicyFormatError("Recovery allow-rule identifier exceeds AVTAB key width")
        rules.append({
            "rule": f"allow {source} {target}:{class_name} {{ {permission} }};",
            "key": key,
            "mask": sum(1 << (object_class["permissions"][name] - 1) for name in permissions),
            "datum_offset": None,
            "permissions": 0,
        })
    return rules


def parse_policy_layout(data):
    """Locate the permissive bitmap, symbols and unconditional recovery allow rules."""
    cursor = Cursor(data)
    magic, identifier_length = cursor.u32s(2)
    if magic != POLICY_MAGIC or identifier_length != len(POLICY_NAME):
        raise PolicyFormatError("Expected an SELinux kernel binary policy")
    if cursor.take(identifier_length) != POLICY_NAME:
        raise PolicyFormatError("Unexpected binary policy identifier")
    policy_version, _config, symbol_count, _object_context_count = cursor.u32s(4)
    if policy_version != POLICY_VERSION or symbol_count != 8:
        raise PolicyFormatError(
            f"Only kernel policy version {POLICY_VERSION} with 8 symbol tables is supported")

    cursor.ebitmap()  # policy capabilities, present from version 22
    bitmap_start = cursor.offset
    permissive_values = cursor.ebitmap()
    bitmap_end = cursor.offset

    common_primaries, common_count = cursor.u32s(2)
    if common_count > len(data) // 8:
        raise PolicyFormatError("Invalid common symbol table size")
    commons = _read_common_table(cursor, common_count)

    class_primaries, class_count = cursor.u32s(2)
    if class_count > len(data) // 8:
        raise PolicyFormatError("Invalid class symbol table size")
    classes = _read_class_table(cursor, class_count, policy_version, commons)

    role_primaries, role_count = cursor.u32s(2)
    if role_count > len(data) // 8:
        raise PolicyFormatError("Invalid role symbol table size")
    _skip_role_table(cursor, role_count, policy_version)

    type_primaries, type_count = cursor.u32s(2)
    if type_count > len(data) // 16:
        raise PolicyFormatError("Invalid type symbol table size")
    type_values = {}
    primary_values = set()
    for _ in range(type_count):
        name_length, value, properties, _bounds = cursor.u32s(4)
        name = cursor.name(name_length)
        if not properties & 0x1:  # only primary types and attributes have values
            continue
        if value == 0 or value > type_primaries or value in primary_values:
            raise PolicyFormatError("Invalid primary type value")
        primary_values.add(value)
        if not properties & 0x2:  # exclude attributes from domain-name lookup
            type_values[name] = value
    if len(primary_values) != type_primaries:
        raise PolicyFormatError("Primary type table is incomplete")
    if common_primaries > common_count or class_primaries > class_count or role_primaries > role_count:
        raise PolicyFormatError("Invalid symbol primary count")
    _skip_remaining_symbols(cursor)
    loop_rules = _required_loop_rules(classes, type_values)
    rules_by_key = {rule["key"]: rule for rule in loop_rules}
    avtab_start = cursor.offset
    avtab_count = cursor.u32()
    if avtab_count > (len(data) - cursor.offset) // 12:
        raise PolicyFormatError("Invalid unconditional AVTAB entry count")
    for _ in range(avtab_count):
        key = struct.unpack("<HHHH", cursor.take(8))
        if key[3] & AVTAB_XPERMS:
            cursor.take(34)  # two selector bytes and eight 32-bit masks
            continue
        datum_offset = cursor.offset
        permissions = cursor.u32()
        rule = rules_by_key.get(key)
        if rule is not None:
            if rule["datum_offset"] is not None:
                raise PolicyFormatError("Duplicate unconditional recovery allow rule")
            rule["datum_offset"] = datum_offset
            rule["permissions"] = permissions
    avtab_end = cursor.offset
    value_names = {value: name for name, value in type_values.items()}
    return {
        "policy_version": policy_version,
        "bitmap_start": bitmap_start,
        "bitmap_end": bitmap_end,
        "type_values": type_values,
        "classes": classes,
        "avtab_start": avtab_start,
        "avtab_end": avtab_end,
        "avtab_count": avtab_count,
        "loop_rules": loop_rules,
        "loop_fd_key": loop_rules[0]["key"],
        "loop_fd_mask": loop_rules[0]["mask"],
        "loop_fd_offset": loop_rules[0]["datum_offset"],
        "loop_fd_permissions": loop_rules[0]["permissions"],
        "permissive_values": permissive_values,
        "permissive_types": {
            value_names.get(value, f"<unknown-type-value:{value}>")
            for value in permissive_values
        },
    }


def encode_ebitmap(bits):
    """Encode an SELinux ebitmap indexed by the policy type values."""
    nodes = {}
    for bit in bits:
        if bit < 0:
            raise PolicyFormatError("Negative permissive type value")
        start = bit // MAP_SIZE * MAP_SIZE
        nodes[start] = nodes.get(start, 0) | (1 << (bit - start))
    if not nodes:
        return struct.pack("<III", MAP_SIZE, 0, 0)
    starts = sorted(nodes)
    highbit = starts[-1] + MAP_SIZE
    output = bytearray(struct.pack("<III", MAP_SIZE, highbit, len(starts)))
    for start in starts:
        output.extend(struct.pack("<IQ", start, nodes[start]))
    return bytes(output)


def require_analyzer(analyzer=None):
    selected = str(analyzer) if analyzer else shutil.which("sepolicy-analyze")
    if not selected or not Path(selected).is_file():
        raise RuntimeError("sepolicy-analyze is unavailable")
    if os.name != "nt" and not os.access(selected, os.X_OK):
        raise RuntimeError("sepolicy-analyze is not executable")
    return str(Path(selected).resolve())


def _run_analyzer(analyzer, policy_path, component):
    try:
        result = subprocess.run([analyzer, str(policy_path), *component],
                                capture_output=True, text=True, check=False)
    except OSError as error:
        raise PolicyFormatError(f"Could not run sepolicy-analyze: {error}") from error
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise PolicyFormatError(f"sepolicy-analyze {' '.join(component)} failed: {detail}")
    return {line.strip() for line in result.stdout.splitlines() if line.strip()}


def inspect_policy(data, analyzer=None):
    layout = parse_policy_layout(data)
    if analyzer is None:
        return {"layout": layout, "domains": None,
                "permissive": layout["permissive_types"]}

    analyzer = require_analyzer(analyzer)
    with tempfile.TemporaryDirectory(prefix="cetus-sepolicy-") as directory:
        policy_path = Path(directory) / "sepolicy"
        policy_path.write_bytes(data)
        domains = _run_analyzer(analyzer, policy_path, ["attribute", DOMAIN_ATTRIBUTE])
        permissive = _run_analyzer(analyzer, policy_path, ["permissive"])
    if not domains or not REQUIRED_DOMAINS.issubset(domains):
        raise PolicyFormatError("Policy domain attribute lacks required recovery domains")
    if not domains.issubset(layout["type_values"]):
        raise PolicyFormatError("Analyzer domain list disagrees with the binary type table")
    if permissive != layout["permissive_types"]:
        raise PolicyFormatError("Analyzer permissive list disagrees with the binary bitmap")
    return {"layout": layout, "domains": domains, "permissive": permissive}


def _validate_factory_domain_identity(factory_data, source, analyzer):
    if analyzer is not None:
        domains = source["domains"]
    else:
        factory_sha256 = hashlib.sha256(factory_data).hexdigest()
        if factory_sha256 != AUDITED_FACTORY_POLICY_SHA256:
            raise PolicyFormatError(
                "Without sepolicy-analyze, generation is limited to the audited factory policy hash")
        domains = REQUIRED_DOMAINS
    missing = REQUIRED_DOMAINS - set(source["layout"]["type_values"])
    if missing or not REQUIRED_DOMAINS.issubset(domains):
        names = ", ".join(sorted(missing or REQUIRED_DOMAINS - set(domains)))
        raise PolicyFormatError(f"Factory policy lacks required recovery domains: {names}")
    return domains


def _apply_recovery_edits(factory_data, layout):
    target_values = {layout["type_values"][name]
                     for name in TARGET_PERMISSIVE_DOMAINS}
    bitmap = encode_ebitmap(layout["permissive_values"] | target_values)
    avtab_start = layout["avtab_start"]
    avtab_end = layout["avtab_end"]
    avtab = bytearray(factory_data[avtab_start:avtab_end])
    count = layout["avtab_count"]
    for rule in layout["loop_rules"]:
        if rule["datum_offset"] is None:
            avtab.extend(struct.pack("<HHHHI", *rule["key"], rule["mask"]))
            count += 1
        else:
            offset = rule["datum_offset"] - avtab_start
            permissions = rule["permissions"] | rule["mask"]
            struct.pack_into("<I", avtab, offset, permissions)
    struct.pack_into("<I", avtab, 0, count)
    return (factory_data[:layout["bitmap_start"]] + bitmap
            + factory_data[layout["bitmap_end"]:avtab_start] + avtab
            + factory_data[avtab_end:])


def patch_policy_bytes(factory_data, analyzer=None):
    source = inspect_policy(factory_data, analyzer)
    domains = _validate_factory_domain_identity(factory_data, source, analyzer)
    if not TARGET_PERMISSIVE_DOMAINS.issubset(domains):
        raise PolicyFormatError("The selected permissive target is not a factory policy domain")
    return _apply_recovery_edits(factory_data, source["layout"])


def validate_policy_candidate(factory_data, candidate_data, analyzer=None):
    factory = inspect_policy(factory_data, analyzer)
    candidate = inspect_policy(candidate_data, analyzer)
    domains = _validate_factory_domain_identity(factory_data, factory, analyzer)
    factory_layout = factory["layout"]
    candidate_layout = candidate["layout"]
    if candidate_layout["policy_version"] != factory_layout["policy_version"]:
        raise PolicyFormatError("Candidate changes the binary policy version")
    if candidate_layout["type_values"] != factory_layout["type_values"]:
        raise PolicyFormatError("Candidate changes the factory primary type table")
    if not TARGET_PERMISSIVE_DOMAINS.issubset(domains):
        raise PolicyFormatError("The selected permissive target is not a factory policy domain")

    target_values = {factory_layout["type_values"][name]
                     for name in TARGET_PERMISSIVE_DOMAINS}
    expected_values = factory_layout["permissive_values"] | target_values
    if candidate_layout["permissive_values"] != expected_values:
        expected_names = sorted(factory_layout["permissive_types"] | TARGET_PERMISSIVE_DOMAINS)
        raise PolicyFormatError(
            "Candidate permissive bitmap differs from the factory bitmap plus "
            + ", ".join(expected_names))

    start = factory_layout["bitmap_start"]
    end = factory_layout["bitmap_end"]
    candidate_start = candidate_layout["bitmap_start"]
    candidate_end = candidate_layout["bitmap_end"]
    if candidate_data != _apply_recovery_edits(factory_data, factory_layout):
        raise PolicyFormatError("Candidate changes bytes outside the required recovery policy edits")
    if encode_ebitmap(expected_values) != candidate_data[candidate_start:candidate_end]:
        raise PolicyFormatError("Candidate permissive bitmap has a non-canonical encoding")
    changed_rules = [rule["rule"] for rule in factory_layout["loop_rules"]
                     if rule["permissions"] & rule["mask"] != rule["mask"]]
    if analyzer is not None:
        expected_domains = factory["permissive"] | TARGET_PERMISSIVE_DOMAINS
        if candidate["permissive"] != expected_domains:
            raise PolicyFormatError("Analyzer found unexpected permissive domains")

    return {
        "factory_sha256": hashlib.sha256(factory_data).hexdigest(),
        "candidate_sha256": hashlib.sha256(candidate_data).hexdigest(),
        "policy_version": candidate_layout["policy_version"],
        "domain_validation": "sepolicy-analyze" if analyzer else "audited_factory_policy_sha256",
        "permissive_domains": sorted(candidate_layout["permissive_types"]),
        "added_permissive_domains": sorted(TARGET_PERMISSIVE_DOMAINS - factory_layout["permissive_types"]),
        "bitmap_offset": start,
        "factory_bitmap_bytes": end - start,
        "candidate_bitmap_bytes": candidate_end - candidate_start,
        "only_permissive_bitmap_changed": not changed_rules,
        "required_allow_rules": [rule["rule"] for rule in factory_layout["loop_rules"]],
        "added_allow_rules": changed_rules,
    }


def generate_policy(factory_path, output_path, analyzer=None):
    analyzer = require_analyzer(analyzer) if analyzer else None
    factory_path = Path(factory_path)
    output_path = Path(output_path)
    if factory_path.resolve() == output_path.resolve():
        raise ValueError("Factory policy and generated output must be different files")
    factory_data = factory_path.read_bytes()
    candidate_data = patch_policy_bytes(factory_data, analyzer)
    report = validate_policy_candidate(factory_data, candidate_data, analyzer)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
            mode="wb", prefix=output_path.name + ".", suffix=".partial",
            dir=output_path.parent, delete=False) as temporary:
        temporary.write(candidate_data)
        temporary_path = Path(temporary.name)
    try:
        os.replace(temporary_path, output_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    report["output"] = str(output_path)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factory-policy", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--analyzer", type=Path,
                        help="Optional sepolicy-analyze executable for a domain cross-check")
    args = parser.parse_args()
    try:
        report = generate_policy(args.factory_policy, args.output, args.analyzer)
    except (OSError, RuntimeError, PolicyFormatError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()