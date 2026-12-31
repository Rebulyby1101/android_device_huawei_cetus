#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise Recovery utility staging prerequisites with a real GNU Make graph."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest


PATCH = Path(__file__).resolve().parent / "patches/orangefox-recovery-relink.patch"
MAKE = shutil.which("make")


def dependency_assignment():
    added = [line[1:] for line in PATCH.read_text(encoding="utf-8").splitlines()
             if line.startswith("+") and not line.startswith("+++")]
    start = next(index for index, line in enumerate(added)
                 if line.startswith("LOCAL_ADDITIONAL_DEPENDENCIES +="))
    result = [added[start]]
    while result[-1].endswith("\\"):
        result.append(added[start + len(result)])
    return "\n".join(result)


@unittest.skipUnless(MAKE, "GNU Make required")
class RecoveryRelinkTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix="recovery-relink-")
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.baseline_ns = time.time_ns() - 120_000_000_000
        self.inputs = [
            "product/system/bin/make_f2fs",
            "product/system/bin/fsck.f2fs",
            "product/system/bin/sload_f2fs",
            "product/system_ext/bin/system_ext_tool",
            "product/system/xbin/optional_tool",
            "product/recovery/root/system/bin/recovery_only",
        ]
        for name in self.inputs:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("original " + name, encoding="utf-8")
            os.utime(path, ns=(self.baseline_ns, self.baseline_ns))
        self.relink = self.root / "relink.py"
        self.relink.write_text(
            "from pathlib import Path\n"
            "import shutil, sys\n"
            "for name in sys.argv[1:]:\n"
            "    path = Path(name)\n"
            "    if path.is_file():\n"
            "        shutil.copyfile(path, Path('staged') / path.name)\n"
            "stamp = Path('staged/.relink-stamp')\n"
            "stamp.write_text(str(int(stamp.read_text()) + 1) if stamp.exists() else '1')\n",
            encoding="utf-8",
        )
        os.utime(self.relink, ns=(self.baseline_ns, self.baseline_ns))
        (self.root / "staged").mkdir()
        self.stamp = self.root / "staged/.relink-stamp"
        self.write_makefile(dependency_assignment())

    def write_makefile(self, assignment):
        makefile = "\n".join([
            "TARGET_OUT_EXECUTABLES := product/system/bin",
            "TARGET_OUT_SYSTEM_EXT_EXECUTABLES := product/system_ext/bin",
            "TARGET_OUT_OPTIONAL_EXECUTABLES := product/system/xbin",
            "RELINK := relink.py",
            "RECOVERY_BINARY_SOURCE_FILES := " + " ".join(self.inputs) + " product/system/bin/keystore",
            "RECOVERY_REQUIRED_MODULE_FILES := " + " ".join(self.inputs),
            assignment,
            "$(file >resolved-deps.txt,$(LOCAL_ADDITIONAL_DEPENDENCIES))",
            ".PHONY: all",
            "all: staged/.relink-stamp",
            "staged/.relink-stamp: $(LOCAL_ADDITIONAL_DEPENDENCIES) | $(RECOVERY_REQUIRED_MODULE_FILES)",
            '\t"' + Path(sys.executable).as_posix() + '" $(RELINK) $(RECOVERY_BINARY_SOURCE_FILES)',
            "",
        ])
        (self.root / "Makefile").write_text(makefile, encoding="utf-8")

    def build(self):
        result = subprocess.run([MAKE, "--no-print-directory", "all"], cwd=self.root,
                                capture_output=True, text=True, timeout=20, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def initial_build(self):
        self.build()
        timestamp = self.baseline_ns + 10_000_000_000
        os.utime(self.stamp, ns=(timestamp, timestamp))
        self.assertEqual(self.stamp.read_text(), "1")

    def update_input(self, name):
        path = self.root / name
        path.write_text(path.read_text(encoding="utf-8") + "\n# updated", encoding="utf-8")
        timestamp = self.baseline_ns + 20_000_000_000
        os.utime(path, ns=(timestamp, timestamp))
        return path

    def assert_refreshed(self, name):
        self.initial_build()
        source = self.update_input(name)
        self.build()
        self.assertEqual(self.stamp.read_text(), "2")
        self.assertEqual((self.root / "staged" / source.name).read_bytes(), source.read_bytes())

    def test_patch_applies_and_reverses_on_recovery_rule(self):
        git = shutil.which("git")
        if not git:
            self.skipTest("Git required")
        source = self.root / "prebuilt/Android.mk"
        source.parent.mkdir()
        before = (
            "include $(CLEAR_VARS)\n"
            "LOCAL_MODULE := relink_binaries\n"
            "LOCAL_MODULE_TAGS := optional\n"
            "LOCAL_MODULE_CLASS := EXECUTABLES\n"
            "LOCAL_MODULE_PATH := $(TARGET_RECOVERY_ROOT_OUT)/\n"
            "LOCAL_POST_INSTALL_CMD += $(RELINK) $(TARGET_RECOVERY_ROOT_OUT)/system/bin $(RECOVERY_BINARY_SOURCE_FILES)\n"
            "TARGET_BINARY_RELINK_FILES := $(filter-out bu, $(notdir $(RECOVERY_BINARY_SOURCE_FILES)))\n"
            "LOCAL_REQUIRED_MODULES += $(TARGET_BINARY_RELINK_FILES)\n"
            "include $(BUILD_PHONY_PACKAGE)\n"
        )
        source.write_bytes(before.encode())
        for arguments in (["--check"], [], ["--check", "--reverse"], ["--reverse"]):
            result = subprocess.run([git, "-c", "core.autocrlf=false", "-c", "core.eol=lf",
                                     "-C", str(self.root), "apply", *arguments, str(PATCH)],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            if not arguments:
                self.assertIn(dependency_assignment(), source.read_text())
        self.assertEqual(source.read_bytes(), before.encode())

    def test_make_f2fs_change_refreshes_staging(self):
        self.assert_refreshed(self.inputs[0])

    def test_fsck_f2fs_change_refreshes_staging(self):
        self.assert_refreshed(self.inputs[1])

    def test_sload_f2fs_change_refreshes_staging(self):
        self.assert_refreshed(self.inputs[2])

    def test_absent_optional_binary_allows_f2fs_staging(self):
        self.assertFalse((self.root / "product/system/bin/keystore").exists())
        self.assert_refreshed(self.inputs[0])

    def test_missing_f2fs_output_is_rebuilt_and_staged(self):
        self.initial_build()
        source = self.root / self.inputs[1]
        source.unlink()
        generator = self.root / "generate-tool.py"
        generator.write_text(
            "from pathlib import Path\n"
            f"Path({self.inputs[1]!r}).write_text('rebuilt fsck')\n",
            encoding="utf-8",
        )
        with (self.root / "Makefile").open("a", encoding="utf-8") as stream:
            stream.write(self.inputs[1] + ":\n\t\"" + Path(sys.executable).as_posix()
                         + "\" generate-tool.py\n")
        self.build()
        self.assertEqual(self.stamp.read_text(), "2")
        self.assertEqual((self.root / "staged/fsck.f2fs").read_text(), "rebuilt fsck")

    def test_relink_script_change_refreshes_staging(self):
        self.initial_build()
        self.update_input("relink.py")
        self.build()
        self.assertEqual(self.stamp.read_text(), "2")

    def test_recovery_output_is_excluded_from_normal_dependencies(self):
        self.initial_build()
        prerequisites = (self.root / "resolved-deps.txt").read_text().split()
        self.assertEqual(set(prerequisites), {"relink.py", *self.inputs[:3]})
        self.update_input(self.inputs[-1])
        self.build()
        self.assertEqual(self.stamp.read_text(), "1")

    def test_unchanged_inputs_preserve_staging(self):
        self.initial_build()
        self.build()
        self.assertEqual(self.stamp.read_text(), "1")

    def test_order_only_prerequisites_reproduce_stale_binary(self):
        self.write_makefile("")
        self.initial_build()
        source = self.update_input(self.inputs[0])
        self.build()
        self.assertEqual(self.stamp.read_text(), "1")
        self.assertNotEqual((self.root / "staged" / source.name).read_bytes(), source.read_bytes())


if __name__ == "__main__":
    unittest.main()
