#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Apply the TeamWin guard on pinned source copies, then exercise its real C++ branches.

Set CETUS_TEAMWIN_SOURCE to either the unmodified or prepared bootable/recovery
checkout. No data volumes, credentials or real mount operations are involved.
"""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parent
PATCH = TOOLS / "patches/twrp-recovery-fbe-timeout.patch"
PRISTINE = {
    "partition.cpp": "a3918ab68581bff78d000f4cc6f05d6acd60f29f410a0b035b6e9c7e367c3f01",
    "partitionmanager.cpp": "755538163751ee7e0c5a614e6016de0bf456a2f8f4f011c4089cf20f14e250d9",
    "twrp.cpp": "1586274f35d325dac18308525dbf501bc79765fe638a70c53937cfad950969ca",
}


def between(source, start, stop):
    begin = source.index(start)
    return source[begin:source.index(stop, begin)]


def harness(tree):
    part, manager, startup = [tree[name].decode("utf-8") for name in PRISTINE]
    text = r'''
#include <cassert>
#include <cstring>
#include <string>
using std::string;
static bool marker;
static int upstream, copies;
#define F_OK 0
[[maybe_unused]] static int access(const char* path, int mode) {
    assert(mode == 0 && std::strcmp(path, "/cetus-recovery-init-diagnostics") == 0);
    return marker ? 0 : -1;
}
#define LOGINFO(...) ((void)0)
enum { TW_IS_FBE, TW_IS_ENCRYPTED, TW_IS_DECRYPTED, TW_CRYPTO_PWTYPE };
struct DataManager {
    static inline int flags[4];
    static void SetValue(int which, int value) { flags[which] = value; }
};
struct TWPartition {
    string Mount_Point;
    bool Can_Be_Encrypted = false, Is_FBE = false, Is_Encrypted = false, Is_Decrypted = true;
    void Setup_Data_Partition(bool);
    void Setup_Data_Media();
    bool Mount(bool);
};
struct TWPartitionManager {
    void Decrypt_Data();
    int Decrypt_Device(string, int);
};
namespace android::keystore { void copySqliteDb() { ++copies; } }
'''
    text += between(part, "static bool CetusFbePending()", "// Ensure /data is not mounted")
    text += "++upstream; }\n"
    text += between(part, "void TWPartition::Setup_Data_Media()", 'LOGINFO("Setting up')
    text += "++upstream; }\n"
    text += between(part, "bool TWPartition::Mount(bool Display_Error)", "int exfat_mounted")
    text += "++upstream; return true; }\n"
    text += between(manager, "void TWPartitionManager::Decrypt_Data()", "TWPartition* Decrypt_Data =")
    text += "++upstream;\n#endif\n}\n"
    text += between(manager, "int TWPartitionManager::Decrypt_Device(string Password, int user_id)",
                    "char crypto_blkdev[")
    text += "++upstream;\n#endif\nreturn 0; }\n"
    text += "static void startup_check() {\n"
    text += between(startup, '#ifdef TW_INCLUDE_CRYPTO\n#ifdef TW_INCLUDE_FBE\n\tif (access(',
                    'Decrypt_Page(skip_decryption, datamedia);')
    text += r'''}
int main() {
    for (bool marked : {false, true}) {
        marker = marked;
        upstream = copies = 0;
        for (int& value : DataManager::flags) value = -1;
        TWPartition data{"/data"}, vendor{"/vendor"};
        TWPartitionManager pm;
        data.Setup_Data_Partition(false);
        data.Setup_Data_Media();
        bool mounted = data.Mount(false);
        pm.Decrypt_Data();
        int result = pm.Decrypt_Device("", 0);
        startup_check();
        if (marked && EXPECT_LOCK) {
            assert(data.Can_Be_Encrypted && data.Is_FBE && data.Is_Encrypted && !data.Is_Decrypted);
            assert(DataManager::flags[TW_IS_FBE] == 1 && DataManager::flags[TW_IS_ENCRYPTED] == 1);
            assert(DataManager::flags[TW_IS_DECRYPTED] == 0 && DataManager::flags[TW_CRYPTO_PWTYPE] == 0);
            assert(!mounted && result == -1 && copies == 0 && upstream == 0);
        } else {
            assert(mounted && result == 0 && !data.Is_FBE && !data.Is_Encrypted);
            for (int value : DataManager::flags) assert(value == -1);
#ifdef TW_INCLUDE_CRYPTO
            assert(upstream == 5 && copies == 1);
#else
            assert(upstream == 3 && copies == 0);
#endif
        }
        upstream = 0;
        vendor.Setup_Data_Partition(false);
        vendor.Setup_Data_Media();
        assert(vendor.Mount(false) && upstream == 2 && !vendor.Is_Encrypted);
    }
}
'''
    return text


class TeamWinFbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = os.environ.get("CETUS_TEAMWIN_SOURCE")
        if not source:
            raise unittest.SkipTest("Set CETUS_TEAMWIN_SOURCE to TeamWin 12.1 bootable/recovery")
        source = Path(source).resolve(strict=True)
        if (source / "orangefox.mk").exists():
            raise ValueError("OrangeFox is not a standalone TeamWin source")
        temp = tempfile.TemporaryDirectory(prefix="cetus fbe ")
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        subprocess.run(["git", "init", "-q"], cwd=cls.root, check=True)
        for name in PRISTINE:
            shutil.copyfile(source / name, cls.root / name)
        if cls.apply("--check", "--reverse", check=False).returncode == 0:
            cls.apply("--reverse")
        cls.original = cls.read()
        if {n: hashlib.sha256(blob).hexdigest() for n, blob in cls.original.items()} != PRISTINE:
            raise ValueError("Unexpected TeamWin FBE source revision")
        cls.apply("--check")
        cls.apply()
        cls.patched = cls.read()

    @classmethod
    def read(cls):
        return {name: (cls.root / name).read_bytes() for name in PRISTINE}

    @classmethod
    def apply(cls, *args, check=True):
        return subprocess.run(["git", "-c", "core.autocrlf=false", "apply", *args, str(PATCH)],
                              cwd=cls.root, timeout=20, capture_output=True, check=check)

    def test_repeat_and_reverse_exactly(self):
        self.assertTrue(all(self.original[n] != self.patched[n] for n in PRISTINE))
        self.assertNotEqual(self.apply("--check", check=False).returncode, 0)
        self.apply("--reverse", "--check")
        self.assertEqual(self.read(), self.patched)
        self.apply("--reverse")
        self.assertEqual(self.read(), self.original)
        self.apply()
        self.assertEqual(self.read(), self.patched)

    @unittest.skipUnless(os.name == "posix", "Host C++17 harness requires POSIX")
    def test_locked_only_for_marked_fbe_recovery(self):
        code = harness(self.patched)
        for crypto, fbe in ((False, False), (True, False), (True, True)):
            with self.subTest(crypto=crypto, fbe=fbe):
                flags = ["-DEXPECT_LOCK=" + str(int(crypto and fbe))]
                if crypto:
                    flags.append("-DTW_INCLUDE_CRYPTO")
                if fbe:
                    flags.append("-DTW_INCLUDE_FBE")
                output = self.root / "host-guard"
                subprocess.run([os.environ.get("CXX", "c++"), "-std=c++17", "-Wall", "-Werror",
                                *flags, "-x", "c++", "-", "-o", str(output)],
                               input=code, text=True, check=True, timeout=90)
                subprocess.run([str(output)], cwd=self.root, check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
