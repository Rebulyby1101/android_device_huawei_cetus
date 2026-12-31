#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the real TeamWin display/input functions with host-side hardware stubs.

Set CETUS_TEAMWIN_SOURCE to a pristine or patched TeamWin bootable/recovery.
All edits and compilation happen in a temporary directory, never the checkout.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parent
DEVICE = TOOLS.parent / "device/huawei/cetus"
if not DEVICE.is_dir():
    DEVICE = TOOLS.parent
HELPER = DEVICE / "recovery/apply-input-display-patch.sh"
FILES = ("minuitwrp/events.cpp", "minuitwrp/graphics.cpp", "minuitwrp/graphics_drm.cpp",
         "twrp-functions.cpp", "minuitwrp/tests/events_protocol_a_test.py")


def section(text, start, end):
    begin = text.index(start)
    return text[begin:text.index(end, begin)]


class TeamWinDisplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = os.environ.get("CETUS_TEAMWIN_SOURCE")
        if not source:
            raise unittest.SkipTest("Set CETUS_TEAMWIN_SOURCE to TeamWin 12.1 bootable/recovery")
        root = Path(source).resolve(strict=True)
        if (root / "orangefox.mk").exists():
            raise ValueError("These tests require TeamWin, not OrangeFox")
        temporary = tempfile.TemporaryDirectory(prefix="cetus teamwin ")
        cls.addClassCleanup(temporary.cleanup)
        cls.top = Path(temporary.name)
        cls.recovery = cls.top / "bootable/recovery"
        for relative in FILES:
            if relative.startswith("minuitwrp/tests/") and not (root / relative).exists():
                continue
            target = cls.recovery / relative
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(root / relative, target)
        cls.apply()

    @classmethod
    def apply(cls):
        subprocess.run(["bash", str(HELPER), "--teamwin", str(cls.top)],
                       check=True, cwd=cls.top, timeout=30, stdout=subprocess.PIPE)

    def compile_run(self, name, code):
        program = self.top / name
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Wextra", "-Werror",
                        "-x", "c++", "-", "-o", str(program)], input=code, text=True, check=True, timeout=90)
        subprocess.run([str(program)], cwd=self.top, check=True, stdout=subprocess.PIPE, timeout=10)

    def test_repeated_patch_with_storage_fix(self):
        storage = TOOLS / "patches/twrp-recovery-storage.patch"
        command = ["git", "-C", str(self.recovery), "apply"]
        if subprocess.run(command + ["--check", str(storage)], capture_output=True).returncode == 0:
            subprocess.run(command + [str(storage)], check=True)
        subprocess.run(command + ["--check", "--reverse", str(storage)], check=True)
        before = {name: (self.recovery / name).read_bytes() for name in FILES}
        self.apply()
        for name, content in before.items():
            self.assertEqual(content, (self.recovery / name).read_bytes(), name)

    def test_touch_protocol_a_and_type_b(self):
        result = subprocess.run(["python3", "-B", str(self.recovery / FILES[-1])],
                                check=True, stdout=subprocess.PIPE, text=True, timeout=120)
        self.assertIn("18/18 passed", result.stdout)

    def test_blank_wake_and_failed_modeset(self):
        drm = (self.recovery / "minuitwrp/graphics_drm.cpp").read_text(encoding="utf-8")
        graphics = (self.recovery / "minuitwrp/graphics.cpp").read_text(encoding="utf-8")
        self.compile_run("drm", r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#define __unused __attribute__((unused))
using GGLubyte = unsigned char;
struct GRSurface { GGLubyte* data; int height=1, row_bytes=1; };
struct drm_surface { GRSurface base; };
struct minui_backend { GRSurface* (*flip)(minui_backend*); };
GGLubyte pixels[] = {7,0,0};
GRSurface draw{pixels}, *draw_buf=&draw, *gr_draw=&draw, gr_mem_surface{pixels};
drm_surface a{{pixels+1}}, b{{pixels+2}}, *drm_surfaces[]={&a,&b};
int current_buffer=0, updates=0, colors=0, commits=0, commit_rc=0;
struct Context { void colorBuffer(Context*, GRSurface*) { ++colors; } } context, *gr_context=&context;
minui_backend backend{}, *gr_backend=&backend;
using drmModeAtomicReqPtr = void*;
int drm_fd=1, DRM_MODE_ATOMIC_ALLOW_MODESET=1;
void* drmModeAtomicAlloc() { return &a; }
void drmModeAtomicFree(void*) {}
int drm_disable_crtc(void*) { return 0; }
int drm_enable_crtc(void*) { return 0; }
int drmModeAtomicCommit(int,void*,int,void*) { ++commits; return commit_rc; }
void update_plane_fb() { ++updates; }
''' + section(drm, 'static bool current_blank_state', ';') + ';\n'
            + section(drm, 'static void drm_blank(', 'static void drm_destroy_surface(')
            + section(drm, 'static GRSurface* drm_flip(', 'static void drm_exit(')
            + section(graphics, 'void gr_flip()', 'static void get_memory_surface(') + r'''
int main() {
    backend.flip = [](minui_backend*) -> GRSurface* { return nullptr; };
    gr_flip(); assert(gr_draw == &draw && colors == 0);
    backend.flip = drm_flip;
    gr_flip(); assert(updates == 0 && current_buffer == 0 && pixels[1] == 0);
    drm_blank(nullptr, false); gr_flip();
    assert(updates == 1 && current_buffer == 1 && pixels[1] == 7);
    drm_blank(nullptr, true); drm_blank(nullptr, true);
    for (int i=0; i<120; ++i) gr_flip();
    assert(commits == 2 && updates == 1 && current_buffer == 1 && pixels[2] == 0);
    commit_rc = -1; drm_blank(nullptr, false); gr_flip();
    assert(current_blank_state && updates == 1 && pixels[2] == 0);
    commit_rc = 0; drm_blank(nullptr, false); gr_flip();
    assert(!current_blank_state && updates == 2 && pixels[2] == 7 && current_buffer == 0);
}
''')

    def test_backlight_limits_and_status(self):
        twrp = (self.recovery / "twrp-functions.cpp").read_text(encoding="utf-8")
        self.compile_run("brightness", r'''
#include <cassert>
#include <cerrno>
#include <cstdlib>
#include <string>
#include <vector>
#define TW_MAX_BRIGHTNESS 4095
#define LOGINFO(...) ((void)0)
static bool present=true, success=true;
static std::vector<std::string> writes;
struct DataManager {
    static int GetIntValue(const char*) { return present; }
    static std::string GetStrValue(const char*) { return "panel"; }
    static void GetValue(const char*, std::string& s) { s = "other"; }
};
struct TWFunc {
    static int Set_Brightness(std::string);
    static bool write_to_file(const std::string&, const std::string& s) {
        writes.push_back(s); return success;
    }
};
''' + section(twrp, 'int TWFunc::Set_Brightness(', 'bool TWFunc::Toggle_MTP(') + r'''
int main() {
    for (int level: {0,1,2048,4095,4096,10000}) {
        writes.clear();
        assert(TWFunc::Set_Brightness(std::to_string(level)) == 0);
        assert(writes == std::vector<std::string>(2, std::to_string(level > 4095 ? 4095 : level)));
    }
    writes.clear();
    for (auto invalid: {"", "-1", "abcd", "1x", "99999999999999999999999"})
        assert(TWFunc::Set_Brightness(invalid) == -1);
    present = false;
    assert(TWFunc::Set_Brightness("2048") == -1 && writes.empty());
    present = true; success = false;
    assert(TWFunc::Set_Brightness("2048") == -1);
}
''')


if __name__ == "__main__":
    unittest.main()
