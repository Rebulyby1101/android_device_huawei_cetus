#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise integrated and standalone recovery paths using temporary source trees."""
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import prepare_recovery as builder


TOOLS = Path(__file__).resolve().parent
ENTRY_MODULES = ("prepare_recovery", "patch_recovery_policy", "check_orangefox_release")


def python_closure():
    pending = list(ENTRY_MODULES)
    modules = set()
    while pending:
        name = pending.pop()
        if name in modules:
            continue
        modules.add(name)
        tree = ast.parse((TOOLS / (name + ".py")).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            for imported in names:
                top_level = imported.split(".")[0]
                if (top_level not in sys.stdlib_module_names
                        and (TOOLS / (top_level + ".py")).is_file()):
                    pending.append(top_level)
    return sorted(modules)


class RecoveryPathTests(unittest.TestCase):
    def test_current_entry_uses_its_device_tree(self):
        root = builder.device_recovery_root()
        self.assertTrue((root / "init.recovery.qcom.rc").is_file())
        self.assertTrue((root.parent / "orangefox-release.json").is_file())

    def test_published_overlay_inputs_are_complete(self):
        tree = ast.parse((TOOLS / "prepare_recovery.py").read_text(encoding="utf-8"))
        assignment = next(node for node in ast.walk(tree) if isinstance(node, ast.Assign)
                          and any(isinstance(target, ast.Name) and target.id == "device_overlays"
                                  for target in node.targets))
        namespace = {"device_root": builder.device_recovery_root()}
        exec(compile(ast.Module(body=[assignment], type_ignores=[]), "device-overlays", "exec"),
             namespace)
        for source, _mode in namespace["device_overlays"].values():
            self.assertTrue(source.is_file(), source)

    def test_release_checker_default_uses_the_selected_device_tree(self):
        import check_orangefox_release as checker
        self.assertEqual(checker.DEFAULT_DEVICE_CONFIG,
                         builder.device_recovery_root().parent / "orangefox.mk")

    def test_only_orangefox_build_instructions_are_published(self):
        readme = (TOOLS.parent / "README.md").read_text(encoding="utf-8")
        self.assertIn("tools/sync_orangefox.sh", readme)
        self.assertIn("--orangefox-image", readme)
        self.assertNotIn("--twrp-image", readme)
        self.assertNotIn("tools/sync_twrp.sh", readme)
        self.assertNotIn("twrp-12.1-cetus", readme)

    def test_published_manifest_matches_the_integrated_fallback(self):
        sync_text = (TOOLS / "sync_orangefox.sh").read_text(encoding="utf-8")
        embedded = sync_text.split("<<'MANIFEST'\n", 1)[1].split("\nMANIFEST", 1)[0] + "\n"
        bundled = TOOLS / "manifests/cetus-orangefox.xml"
        self.assertEqual(bundled.read_text(encoding="utf-8"), embedded)
        manifest = ET.fromstring(embedded)
        revisions = {project.attrib["path"]: project.attrib["revision"]
                     for project in manifest.findall("project")}
        config = builder.device_recovery_root().parent / "orangefox-release.json"
        pins = json.loads(config.read_text(encoding="utf-8"))["components"]
        self.assertEqual(revisions["bootable/recovery"], pins["recovery"]["revision"])
        self.assertEqual(revisions["vendor/recovery"], pins["vendor"]["revision"])
        platform = {item.get("path"): item.get("revision") for item in manifest.findall("extend-project")}
        self.assertEqual(platform["system/vold"], "a164ba05c5fef288059774a776b2e6e1119957cf")
        self.assertEqual(platform["external/f2fs-tools"], "2a83ad1ac78b987352ddbabd0d5f944114910638")

    def test_overlay_map_resolves_in_both_layouts(self):
        tree = ast.parse((TOOLS / "prepare_recovery.py").read_text(encoding="utf-8"))
        branch = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "main")
        index = next(index for index, node in enumerate(branch.body)
                     if isinstance(node, ast.Assign)
                     and any(isinstance(target, ast.Name) and target.id == "device_overlays"
                             for target in node.targets))
        statements = ast.Module(body=branch.body[index - 1:index + 1], type_ignores=[])
        for layout in ("integrated", "standalone", "device/huawei/cetus"):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as directory:
                checkout = Path(directory) / layout
                device = checkout / "device/huawei/cetus" if layout == "integrated" else checkout
                root = device / "recovery/root"
                root.mkdir(parents=True)
                with patch.object(builder, "__file__", str(checkout / "tools/prepare_recovery.py")):
                    self.assertEqual(builder.device_recovery_root(), root)
                    namespace = dict(vars(builder))
                    exec(compile(statements, "overlay-paths", "exec"), namespace)
                self.assertEqual(namespace["device_root"], root)
                for source, _mode in namespace["device_overlays"].values():
                    self.assertTrue(source.is_relative_to(device / "recovery"), source)
                self.assertEqual(namespace["device_overlays"]["system/etc/recovery.fstab"][0],
                                 device / "recovery/twrp.fstab")

    def test_missing_overlay_tree_reports_the_project(self):
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory)
            with patch.object(builder, "__file__", str(checkout / "tools/prepare_recovery.py")):
                with self.assertRaisesRegex(FileNotFoundError, "Cetus recovery overlays"):
                    builder.device_recovery_root()

    def test_help_runs_from_only_the_python_import_closure(self):
        modules = python_closure()
        environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        environment.pop("PYTHONPATH", None)
        for layout in ("integrated", "standalone", "device/huawei/cetus"):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory() as directory:
                checkout = Path(directory) / layout
                tools = checkout / "tools"
                tools.mkdir(parents=True)
                for name in modules:
                    shutil.copyfile(TOOLS / (name + ".py"), tools / (name + ".py"))
                for name in ENTRY_MODULES:
                    result = subprocess.run([sys.executable, "-B", str(tools / (name + ".py")), "--help"],
                                            cwd=directory, env=environment, capture_output=True,
                                            text=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn("usage:", result.stdout.lower())


STUB = r'''
import json
import os
from pathlib import Path
import subprocess
import sys

name = Path(sys.argv[0]).name
args = sys.argv[1:]
with open(os.environ["RECOVERY_PATH_LOG"], "a", encoding="utf-8") as log:
    log.write(json.dumps([name, args]) + "\n")
if name == "python3":
    assert Path(args[0]).name == "check_orangefox_release.py"
    for flag in ("--release-config", "--device-config"):
        assert Path(args[args.index(flag) + 1]).is_file(), args
elif name == "rsync":
    assert not os.path.samefile(args[-2], args[-1]), "self rsync"
    sys.exit(subprocess.call([os.environ["RECOVERY_PATH_RSYNC"], *args]))
elif name == "git" and "--numstat" in args:
    print("1\t1\tminuitwrp/events.cpp")
elif name == "patch":
    assert Path(args[args.index("-d") + 1]).is_dir(), args
    assert sys.stdin.buffer.read(), "empty patch"
'''


@unittest.skipUnless(os.name == "posix" and shutil.which("bash") and shutil.which("rsync"),
                     "Shell path regressions require POSIX bash and rsync")
class RecoveryShellPathTests(unittest.TestCase):
    def fixture(self, directory, layout, orangefox=True):
        base = Path(directory)
        source = base / "Android source"
        checkout = base / "local checkout"
        if layout == "in-source":
            checkout = source / "device/huawei/cetus"
        device = checkout / "device/huawei/cetus" if layout == "integrated" else checkout
        (device / "recovery/root").mkdir(parents=True)
        recovery = builder.device_recovery_root().parent
        for name in ("orangefox-release.json", "orangefox.mk"):
            shutil.copyfile(recovery / name, device / "recovery" / name)
        tools = checkout / "tools"
        tools.mkdir(exist_ok=True)
        for name in ("build_recovery.sh", "sync_orangefox.sh", "sync_twrp.sh"):
            shutil.copyfile(TOOLS / name, tools / name)
        shutil.copyfile(recovery / "apply-input-display-patch.sh", device / "recovery/apply-input-display-patch.sh")
        shutil.copytree(recovery / "patches", device / "recovery/patches")
        shutil.copytree(TOOLS / "patches", tools / "patches")
        (tools / "manifests").mkdir()
        if layout != "integrated":
            sync_text = (TOOLS / "sync_orangefox.sh").read_text(encoding="utf-8")
            manifest = sync_text.split("<<'MANIFEST'\n", 1)[1].split("\nMANIFEST", 1)[0]
            (tools / "manifests/cetus-orangefox.xml").write_text(manifest + "\n", encoding="utf-8")
        for relative in ("system/core", "system/vold", "build/make", "external/f2fs-tools",
                         "bootable/recovery", "vendor/recovery", "vendor/twrp/config"):
            (source / relative).mkdir(parents=True, exist_ok=True)
        (source / "vendor/twrp/config/common.mk").touch()
        (source / "bootable/recovery/minuitwrp").mkdir()
        (source / "bootable/recovery/minuitwrp/events.cpp").touch()
        if orangefox:
            (source / "bootable/recovery/orangefox.mk").touch()
            (source / "vendor/recovery/OrangeFox_A12.sh").touch()
        (source / "build/envsetup.sh").write_text(
            'lunch() { [ "$1" = twrp_cetus-eng ]; }\n'
            'm() { printf "%s|%s\n" "$*" "$NOT_ORANGEFOX" > "$RECOVERY_PATH_BUILD"; }\n',
            encoding="utf-8")
        target = source / "device/huawei/cetus"
        target.parent.mkdir(parents=True, exist_ok=True)
        if layout == "symlink":
            target.symlink_to(device, target_is_directory=True)
        target.mkdir(exist_ok=True)
        (target / ".git").mkdir()
        (target / ".git/keep").write_text("target metadata", encoding="utf-8")
        if layout not in ("in-source", "symlink"):
            (device / ".git").mkdir()
            (device / ".git/source").write_text("source metadata", encoding="utf-8")
        commands = base / "commands"
        commands.mkdir()
        for name in ("repo", "python3", "rsync", "git", "patch"):
            command = commands / name
            command.write_text("#!" + sys.executable + "\n" + STUB, encoding="utf-8")
            command.chmod(0o755)
        environment = dict(os.environ, PATH=str(commands) + os.pathsep + os.environ["PATH"],
                           RECOVERY_PATH_LOG=str(base / "events.jsonl"),
                           RECOVERY_PATH_BUILD=str(base / "build.log"),
                           RECOVERY_PATH_RSYNC=shutil.which("rsync"),
                           PYTHONDONTWRITEBYTECODE="1")
        return source, device, tools, environment

    def run_entry(self, tools, script, source, environment):
        result = subprocess.run(["bash", str(tools / script), str(source), "2"],
                                env=environment, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return [json.loads(line) for line in
                Path(environment["RECOVERY_PATH_LOG"]).read_text(encoding="utf-8").splitlines()]

    def test_build_entries_and_repeated_runs_preserve_device_metadata(self):
        for layout in ("integrated", "standalone", "in-source", "symlink"):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory(prefix="recovery paths ") as directory:
                source, device, tools, environment = self.fixture(directory, layout)
                for _attempt in range(2):
                    events = self.run_entry(tools, "build_recovery.sh", source, environment)
                    check = next(args for command, args in events if command == "python3")
                    self.assertEqual(Path(check[check.index("--device-config") + 1]),
                                     device / "recovery/orangefox.mk")
                    copies = [args for command, args in events if command == "rsync"]
                    self.assertEqual(bool(copies), layout in ("integrated", "standalone"))
                    self.assertEqual((source / "device/huawei/cetus/.git/keep").read_text(),
                                     "target metadata")
                    self.assertFalse((source / "device/huawei/cetus/.git/source").exists())
                    self.assertEqual(Path(environment["RECOVERY_PATH_BUILD"]).read_text().strip(),
                                     "recoveryimage -j2|")

    def test_sync_entries_write_the_fixed_release_manifest(self):
        for layout in ("integrated", "standalone", "in-source"):
            with self.subTest(layout=layout), tempfile.TemporaryDirectory(prefix="recovery paths ") as directory:
                source, device, tools, environment = self.fixture(directory, layout)
                events = self.run_entry(tools, "sync_orangefox.sh", source, environment)
                check = next(args for command, args in events if command == "python3")
                self.assertEqual(Path(check[check.index("--release-config") + 1]),
                                 device / "recovery/orangefox-release.json")
                manifest = ET.parse(source / ".repo/local_manifests/cetus-orangefox.xml").getroot()
                pins = json.loads((device / "recovery/orangefox-release.json").read_text())["components"]
                projects = {item.attrib["path"]: item.attrib["revision"]
                            for item in manifest.findall("project")}
                self.assertEqual(projects["bootable/recovery"], pins["recovery"]["revision"])
                self.assertEqual(projects["vendor/recovery"], pins["vendor"]["revision"])
                self.assertFalse(Path(environment["RECOVERY_PATH_BUILD"]).exists())

    def test_prepare_only_applies_orangefox_patches_without_building(self):
        with tempfile.TemporaryDirectory(prefix="prepare only ") as tmp:
            source, _device, tools, env = self.fixture(tmp, "integrated")
            env["CETUS_RECOVERY_PREPARE_ONLY"] = "1"
            events = self.run_entry(tools, "build_recovery.sh", source, env)
            patches = {Path(args[-1]).name for cmd, args in events if cmd == "git" and "apply" in args}
            self.assertTrue({"orangefox-recovery-fbe-timeout.patch", "orangefox-recovery-battery.patch",
                             "orangefox-recovery-brightness.patch", "orangefox-recovery-cli.patch",
                             "orangefox-recovery-apex.patch", "orangefox-recovery-relink.patch",
                             "orangefox-vold-keystore-timeout.patch", "orangefox-f2fs-tools.patch"} <= patches)
            self.assertFalse(any(p.startswith("twrp-recovery-") for p in patches))
            self.assertFalse(Path(env["RECOVERY_PATH_BUILD"]).exists())

    def test_incomplete_or_non_fox_build_refused_before_copy_and_patching(self):
        for layout in ("integrated", "standalone", "in-source", "symlink"):
            for missing in ("bootable/recovery/orangefox.mk", "vendor/recovery/OrangeFox_A12.sh"):
                with self.subTest(layout=layout, missing=missing), tempfile.TemporaryDirectory() as tmp:
                    source, _device, tools, env = self.fixture(tmp, layout)
                    (source / missing).unlink()
                    for prepare in ("0", "1"):
                        result = subprocess.run(["bash", str(tools / "build_recovery.sh"), str(source)],
                                                env={**env, "CETUS_RECOVERY_PREPARE_ONLY": prepare},
                                                capture_output=True, text=True, timeout=30)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn("requires OrangeFox R12.1", result.stderr)
                        self.assertFalse(Path(env["RECOVERY_PATH_LOG"]).exists())
                        self.assertFalse(Path(env["RECOVERY_PATH_BUILD"]).exists())

    def test_obsolete_sync_and_foreign_checkout_are_refused_before_repo_init(self):
        with tempfile.TemporaryDirectory(prefix="old recovery ") as tmp:
            source, _device, tools, env = self.fixture(tmp, "integrated", orangefox=False)
            (source / "bootable/recovery/Android.mk").touch()
            for script in ("sync_twrp.sh", "sync_orangefox.sh"):
                result = subprocess.run(["bash", str(tools / script), str(source)], env=env,
                                        capture_output=True, text=True, timeout=30)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("OrangeFox", result.stderr)
                self.assertFalse(Path(env["RECOVERY_PATH_LOG"]).exists())
                self.assertFalse((source / ".repo").exists())


if __name__ == "__main__":
    unittest.main()
