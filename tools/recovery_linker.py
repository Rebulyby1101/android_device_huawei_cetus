# SPDX-License-Identifier: Apache-2.0
"""Validate the system recovery executable's AArch64 dynamic linkage."""
from collections import deque
import posixpath
import stat

from elf_file import ElfFile


LIBRARY_DIRECTORIES = ("system/lib64", "system/lib64/bootstrap")
RUNTIME_LIBRARIES = {"ld-android.so": "system/bin/linker64"}


class RecoveryLinkageError(ValueError):
    """A linkage failure with its JSON-serializable report in .report."""

    def __init__(self, report):
        self.report = report
        problems = [
            f"Missing library {item['library']} required by {item['requester']} "
            f"(searched {', '.join(item['searched'])})"
            for item in report["missing_libraries"]
        ]
        problems.extend(f"Missing symbols in {path} ({', '.join(names)})"
                        for path, names in report["missing_symbols"].items())
        problems.extend(f"Invalid object {path} ({reason})"
                        for path, reason in report["invalid_objects"].items())
        super().__init__("Recovery linkage validation failed\n" + "\n".join(problems))


def _ramdisk_path(path):
    if "\\" in path or "\0" in path:
        raise ValueError(f"Invalid ramdisk path {path!r}")
    path = posixpath.normpath(path).lstrip("/")
    if path in ("", ".", "..") or path.startswith("../"):
        raise ValueError(f"Invalid ramdisk path {path!r}")
    return path


def _resolve_file(files, path, system_only=False):
    """Resolve file and directory symlinks in a newc Entry dictionary."""
    path = _ramdisk_path(path)
    for _ in range(40):
        if system_only and not path.startswith("system/"):
            raise ValueError(f"Recovery library resolves outside /system at {path}")
        parts = path.split("/")
        for count in range(1, len(parts) + 1):
            prefix = "/".join(parts[:count])
            entry = files.get(prefix)
            if entry is not None and stat.S_ISLNK(entry.mode):
                target = entry.data.decode("utf-8")
                if not target:
                    raise ValueError(f"Empty symlink at {prefix}")
                path = _ramdisk_path(posixpath.join(posixpath.dirname(prefix),
                                                   target, *parts[count:]))
                break
            if entry is not None and count < len(parts) and not stat.S_ISDIR(entry.mode):
                raise ValueError(f"Expected a directory at {prefix}")
        else:
            entry = files.get(path)
            if entry is None:
                return None
            if not entry.is_file:
                raise ValueError(f"Expected a regular file at {path}")
            return path, entry
    raise ValueError(f"Symlink loop or excessive symlink depth at {path}")


def validate_recovery_linkage(files, executable="system/bin/recovery"):
    """Return a JSON-serializable closure report or raise RecoveryLinkageError.

    Each loaded object must be little-endian ELF64 AArch64. Dependencies use
    system/lib64 before system/lib64/bootstrap. ld-android.so is provided by
    system/bin/linker64. Library symlinks stay within system/. Strong GLOBAL
    imports are matched by name against public GLOBAL and WEAK definitions
    throughout this executable's closure, including its own definitions.
    """
    executable = _ramdisk_path(executable)
    report = {
        "executable": executable,
        "library_search_paths": list(LIBRARY_DIRECTORIES),
        "runtime_libraries": dict(RUNTIME_LIBRARIES),
        "symbol_versions_checked": False,
        "objects": {},
        "checked_binaries": 0,
        "missing_libraries": [],
        "missing_symbols": {},
        "invalid_objects": {},
        "passed": False,
    }
    queue = deque([(executable, False)])
    visited = set()
    while queue:
        requested_path, system_only = queue.popleft()
        try:
            resolved = _resolve_file(files, requested_path, system_only)
            if resolved is None:
                raise ValueError("File is absent from the ramdisk")
            path, entry = resolved
            if path in visited:
                continue
            visited.add(path)
            elf = ElfFile(entry.data)
            if elf.bits != 64 or elf.machine != 183 or elf.endian != "<":
                raise ValueError("Expected a little-endian ELF64 AArch64 object")
            needed = elf.needed_libraries()
            symbols = list(elf.dynamic_symbols())
        except ValueError as error:
            report["invalid_objects"][requested_path] = str(error)
            continue

        exports = sorted({s.name for s in symbols if s.name and s.section_index != 0
                          and s.binding in (1, 2) and s.visibility in (0, 3)})
        required = sorted({s.name for s in symbols if s.name
                           and s.section_index == 0 and s.binding == 1})
        weak = sorted({s.name for s in symbols if s.name
                       and s.section_index == 0 and s.binding == 2})
        record = {"needed": needed, "dependencies": {}, "exports": exports,
                  "required_symbols": required, "weak_undefined_symbols": weak,
                  "resolved_symbols": {}}
        report["objects"][path] = record
        for library in needed:
            if library in ("", ".", "..") or posixpath.basename(library) != library or "\\" in library:
                report["invalid_objects"][path] = f"Unexpected DT_NEEDED path {library!r}"
                continue
            if library in RUNTIME_LIBRARIES:
                candidates = [RUNTIME_LIBRARIES[library]]
            else:
                candidates = [f"{directory}/{library}" for directory in LIBRARY_DIRECTORIES]
            found = None
            for candidate in candidates:
                try:
                    found = _resolve_file(files, candidate, system_only=True)
                except ValueError as error:
                    report["invalid_objects"][candidate] = str(error)
                    break
                if found is not None:
                    break
            if found is None:
                record["dependencies"][library] = None
                report["missing_libraries"].append({
                    "requester": path, "library": library, "searched": candidates,
                })
                continue
            resolved_path, _ = found
            record["dependencies"][library] = {"path": candidate, "resolved_path": resolved_path}
            queue.append((resolved_path, True))

    providers = {}
    for path, record in report["objects"].items():
        for name in record["exports"]:
            providers.setdefault(name, path)
    for path, record in report["objects"].items():
        missing = []
        for name in record["required_symbols"]:
            if name in providers:
                record["resolved_symbols"][name] = providers[name]
            else:
                missing.append(name)
        if missing:
            report["missing_symbols"][path] = missing
    report["checked_binaries"] = len(report["objects"])
    report["passed"] = not (report["missing_libraries"] or report["missing_symbols"]
                            or report["invalid_objects"])
    if not report["passed"]:
        raise RecoveryLinkageError(report)
    return report
