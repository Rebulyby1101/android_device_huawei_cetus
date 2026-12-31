#!/usr/bin/env python3
"""Validate the OrangeFox release selected for the Mate 50 recovery build."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


REQUIRED_RELEASE = "R12.1"
LEGACY_MECHANISM = "legacy-FOX_VERSION"
DEFAULT_DEVICE_CONFIG = (
    Path(__file__).resolve().parents[1] / "device/huawei/cetus/recovery/orangefox.mk"
)
if not DEFAULT_DEVICE_CONFIG.is_file():
    DEFAULT_DEVICE_CONFIG = Path(__file__).resolve().parents[1] / "recovery/orangefox.mk"
COMPONENTS = (
    ("recovery", "bootable/recovery", "orangefox.mk"),
    ("vendor", "vendor/recovery", "OrangeFox_A12.sh"),
)
RELEASE_PATTERNS = {
    "recovery": re.compile(
        r"^\s*FOX_INTERNAL_RELEASE\s*:?=\s*(R[0-9]+(?:\.[0-9]+)*)\s*(?:#.*)?$",
        re.MULTILINE,
    ),
    "vendor": re.compile(
        r"^\s*export\s+FOX_INTERNAL_RELEASE=[\"']?(R[0-9]+(?:\.[0-9]+)*)[\"']?\s*(?:#.*)?$",
        re.MULTILINE,
    ),
}
LEGACY_PATTERNS = {
    "recovery": re.compile(
        r"""^[ \t]*LOCAL_CFLAGS[ \t]*\+=[ \t]+-DFOX_VERSION='"\$\(FOX_VERSION\)"'[ \t]*(?:#.*)?$""",
        re.MULTILINE,
    ),
    "vendor": re.compile(
        r'^[ \t]*(?:export[ \t]+)?FOX_BUILD='
        r'(?:"\$(?:FOX_VERSION|\{FOX_VERSION\})"|\$(?:FOX_VERSION|\{FOX_VERSION\}))'
        r'[ \t]*(?:#.*)?$',
        re.MULTILINE,
    ),
}
LEGACY_ASSIGNMENTS = {
    "recovery": re.compile(
        r"^[ \t]*LOCAL_CFLAGS[ \t]*\+=[ \t]+-DFOX_VERSION=([^#\r\n]*)",
        re.MULTILINE,
    ),
    "vendor": re.compile(
        r"^[ \t]*(?:export[ \t]+)?FOX_BUILD=([^#\r\n]*)",
        re.MULTILINE,
    ),
}
LEGACY_VALUES = {
    "recovery": {"'\"$(FOX_VERSION)\"'", "'\"Unofficial\"'"},
    "vendor": {
        "$FOX_VERSION", "${FOX_VERSION}", '"$FOX_VERSION"', '"${FOX_VERSION}"',
        "Unofficial", '"Unofficial"', "'Unofficial'",
    },
}
INTERNAL_RELEASE_ASSIGNMENT = re.compile(
    r"^[ \t]*(?:(?:override|export)[ \t]+)*FOX_INTERNAL_RELEASE[ \t]*[:?+!]*=",
    re.MULTILINE,
)
DEVICE_VERSION_ASSIGNMENT = re.compile(
    r"^[ \t]*(?:(?:override|export)[ \t]+)*FOX_VERSION[ \t]*([:?+!]*=)"
    r"[ \t]*([^#\r\n]*)(?:#.*)?$",
    re.MULTILINE,
)
MAKE_DEFINE = re.compile(
    r"^[ \t]*(?:(?:override|export)[ \t]+)*define[ \t]+[^\n]*\n"
    r".*?^[ \t]*endef[ \t]*(?:#.*)?$",
    re.MULTILINE | re.DOTALL,
)


def declared_release(text, component):
    releases = RELEASE_PATTERNS[component].findall(text)
    if len(releases) != 1:
        raise ValueError(f"Expected one canonical {component} release declaration, found {len(releases)}")
    return releases[0]


def load_release_config(path):
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(config, dict):
        raise ValueError("Release configuration must be a JSON object")
    for key, expected in (
        ("required_release", REQUIRED_RELEASE),
        ("mechanism", LEGACY_MECHANISM),
        ("release_type", "community"),
    ):
        if config.get(key) != expected:
            raise ValueError(f"Release configuration {key} must equal {expected}")
    components = config.get("components")
    if not isinstance(components, dict):
        raise ValueError("Release configuration must contain component pins")
    for component, _, _ in COMPONENTS:
        pin = components.get(component)
        if not isinstance(pin, dict):
            raise ValueError(f"Missing {component} repository and revision")
        if not isinstance(pin.get("repository"), str) or not pin["repository"].strip():
            raise ValueError(f"Missing {component} repository")
        revision = pin.get("revision")
        if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise ValueError(f"Expected a full 40-character {component} revision")
    reference = config.get("reference")
    if not isinstance(reference, dict):
        raise ValueError("Missing historical community release reference")
    for key in ("repository", "tag", "code_base"):
        if not isinstance(reference.get(key), str) or not reference[key].strip():
            raise ValueError(f"Missing reference {key}")
    for key, length in (("device_tree_revision", 40), ("image_sha256", 64)):
        value = reference.get(key)
        if not isinstance(value, str) or not re.fullmatch(rf"[0-9a-f]{{{length}}}", value):
            raise ValueError(f"Expected a full {length}-character reference {key}")
    return config


def legacy_mechanism(text, component):
    text = text.replace("\r\n", "\n")
    if INTERNAL_RELEASE_ASSIGNMENT.search(text):
        raise ValueError("FOX_INTERNAL_RELEASE is incompatible with legacy FOX_VERSION verification")
    if DEVICE_VERSION_ASSIGNMENT.search(text):
        raise ValueError("Legacy sources override the device FOX_VERSION")
    values = LEGACY_ASSIGNMENTS[component].findall(text)
    if any(value.strip() not in LEGACY_VALUES[component] for value in values):
        raise ValueError(f"Unexpected {component} legacy version override")
    if not LEGACY_PATTERNS[component].search(text):
        raise ValueError(f"Missing legacy {component} FOX_VERSION mechanism")
    return LEGACY_MECHANISM


def device_release(text):
    # Shell exports inside Make defines pass the selected value to packaging.
    # Only the Make assignments outside those recipe bodies select the release.
    if re.search(
        r"^[ \t]*(?:(?:override|export)[ \t]+)*define[ \t]+FOX_VERSION(?:[ \t]|$)",
        text, re.MULTILINE,
    ):
        raise ValueError("Device FOX_VERSION must use one := assignment")
    assignments = DEVICE_VERSION_ASSIGNMENT.findall(MAKE_DEFINE.sub("", text))
    if len(assignments) != 1:
        raise ValueError(f"Expected one device FOX_VERSION assignment, found {len(assignments)}")
    operator, value = assignments[0]
    if operator != ":=" or value.strip() != REQUIRED_RELEASE:
        raise ValueError(f"Device must declare FOX_VERSION := {REQUIRED_RELEASE}")
    return value.strip()


def check_source(source_dir, release_config=None, device_config=None):
    source_dir = Path(source_dir)
    report = {"required_release": REQUIRED_RELEASE, "source_dir": str(source_dir),
              "components": {}, "errors": []}
    config = None
    if release_config is not None:
        report["release_config"] = str(release_config)
        try:
            config = load_release_config(release_config)
        except (OSError, UnicodeError, ValueError) as error:
            report["errors"].append(f"Release configuration inspection failed: {error}")
            report["passed"] = False
            return report
        report["mechanism"] = config["mechanism"]
        report["release_type"] = config["release_type"]
        report["reference"] = config["reference"]
        selected_device_config = Path(device_config or DEFAULT_DEVICE_CONFIG)
        report["device_config"] = str(selected_device_config)
        try:
            report["device_release"] = device_release(
                selected_device_config.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as error:
            report["errors"].append(f"Device configuration inspection failed: {error}")
    for component, project, filename in COMPONENTS:
        project_dir = source_dir / project
        record = {"project": project, "file": filename}
        report["components"][component] = record
        try:
            working_bytes = (project_dir / filename).read_bytes()
            record["revision"] = subprocess.check_output(
                ["git", "-C", str(project_dir), "rev-parse", "HEAD"],
                text=True, stderr=subprocess.PIPE,
            ).strip()
            upstream_bytes = subprocess.check_output(
                ["git", "-C", str(project_dir), "show", f"{record['revision']}:{filename}"],
                stderr=subprocess.PIPE,
            )
        except (OSError, subprocess.CalledProcessError) as error:
            report["errors"].append(f"{component} inspection failed: {error}")
            continue
        if config is not None:
            pin = config["components"][component]
            record["repository"] = pin["repository"]
            record["expected_revision"] = pin["revision"]
            if record["revision"] != pin["revision"]:
                report["errors"].append(
                    f"{component} HEAD {record['revision']} differs from pinned {pin['revision']}"
                )
        for name, content in (("working", working_bytes), ("committed", upstream_bytes)):
            record[f"{name}_sha256"] = hashlib.sha256(content).hexdigest()
            try:
                text = content.decode("utf-8")
                if config is not None:
                    record[f"{name}_mechanism"] = legacy_mechanism(text, component)
                else:
                    release = declared_release(text, component)
                    record[f"{name}_release"] = release
                    if release != REQUIRED_RELEASE:
                        report["errors"].append(
                            f"{component} {name} release {release} differs from required {REQUIRED_RELEASE}"
                        )
            except (UnicodeError, ValueError) as error:
                report["errors"].append(f"{component} {name} inspection failed: {error}")
    report["passed"] = not report["errors"]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--release-config", type=Path,
                        help="Opt in to pinned historical community release verification")
    parser.add_argument("--device-config", type=Path,
                        help="Device Make configuration (defaults to this repository's cetus config)")
    args = parser.parse_args()
    report = check_source(args.source_dir.resolve(), args.release_config, args.device_config)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
