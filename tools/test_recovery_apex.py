#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""APEX loop regressions with mocked syscalls and normal sync/build entry points.

Run on Linux with Python 3, git, bash and a C++17 compiler. All generated files
stay in temporary directories. Device access and Android builds are unnecessary.
"""
import hashlib
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import unittest


TOOLS = Path(__file__).resolve().parent
PATCH = TOOLS / "patches/orangefox-recovery-apex.patch"
SYNC = TOOLS / "sync_orangefox.sh"
BUILD = TOOLS / "build_recovery.sh"
CORE_REVISION = "a120c3f76faa1f436acb52aa51467e7dfba0a236"
UPSTREAM_SHA256 = "ef9f72b95ec44f3ddb05b871fe5e8fd909cd86075f1d4cbea5ccace1b8fe376e"


def patch_sources():
    text = PATCH.read_text(encoding="utf-8")
    header = re.search(r"^@@ -1,(\d+) \+1,(\d+) @@\n", text, re.MULTILINE)
    if header is None:
        raise ValueError("Expected one common APEX patch hunk")
    lines = text[header.end():].splitlines(keepends=True)
    if any(line[:1] not in (" ", "+", "-") for line in lines):
        raise ValueError("Unexpected APEX patch hunk contents")
    before = "".join(line[1:] for line in lines if line[0] in " -")
    after = "".join(line[1:] for line in lines if line[0] in " +")
    if (len(before.splitlines()), len(after.splitlines())) != tuple(map(int, header.groups())):
        raise ValueError("APEX patch line counts disagree with its hunk header")
    unmount = "umount2(APEX_BASE, MNT_DETACH)"
    tail = "\nbool twrpApex::Unmount() {\n\treturn (" + unmount + " == 0);\n}\n"
    return before + tail, after + tail


def image_methods(source):
    start = source.index("std::string twrpApex::unzipImage(")
    end = source.index("bool twrpApex::Unmount()", start)
    return source[start:end]


HARNESS = r'''
#include <algorithm>
#include <cassert>
#include <cerrno>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <linux/fs.h>
#include <linux/loop.h>
#include <map>
#include <regex>
#include <set>
#include <string>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
#include <utility>
#include <vector>

static std::string failure;
static std::map<int, std::string> fds;
struct Archive {
    std::string path;
    int fd;
    bool compressed;
};
using ZipArchiveHandle = int;
struct ZipEntry { std::string name; };
static std::map<int, Archive> archives;
static std::vector<std::string> archive_paths;
static std::set<int> original_fds;
static std::set<std::string> temporary_paths;
static std::set<std::string> extracted_payloads;
static int next_archive = 1;
static int inner_opens = 0;
static bool capex_scenario() {
    return failure == "capex" || failure.find("capex_") == 0;
}
static std::set<int> attached;
static std::set<std::string> directories;
static std::set<std::string> regular_files;
static std::vector<std::string> mount_targets;
static std::vector<int> nodes;
static const std::vector<int> free_numbers = {7, 11};
static size_t free_index = 0;
static int next_fd = 40;
static int clears = 0;
static int mount_attempts = 0;
static int removes = 0;
static int status_calls = 0;
static constexpr off_t payload_size = 274432;

static const char* fake_basename(const char* path) {
    const char* slash = std::strrchr(path, '/');
    return slash ? slash + 1 : path;
}
static size_t fake_strlcpy(char* dst, const char* src, size_t size) {
    std::snprintf(dst, size, "%s", src);
    return std::strlen(src);
}
static void fake_log(const char*, ...) {}
static int fake_close(int fd) {
    assert(std::none_of(archives.begin(), archives.end(), [&](const auto& entry) {
        return entry.second.fd == fd;
    }));
    original_fds.erase(fd);
    assert(fds.erase(fd) == 1);
    return 0;
}
static int fake_access(const char* path, int mode) {
    assert(mode == F_OK);
    const std::string name(path);
    if (name == "missing.apex" || name == "missing.capex" ||
        (capex_scenario() && name == "com.android.media.swcodec.apex")) {
        errno = ENOENT;
        return -1;
    }
    return 0;
}
static int fake_open(const char* path, int flags, ...) {
    const std::string name(path);
    assert((flags & O_CLOEXEC) != 0);
    if ((failure == "control_open" && name == "/dev/loop-control") ||
        (failure == "payload_open" && name.find("/tmp/") == 0 &&
         (flags & O_ACCMODE) == O_RDONLY) ||
        (failure == "payload_output" && (flags & O_ACCMODE) == O_WRONLY) ||
        (failure == "loop_open" && name.find("/dev/block/loop") == 0)) {
        errno = EACCES;
        return -1;
    }
    fds.emplace(next_fd, name);
    return next_fd++;
}
static int fake_mkostemp(char* path, int flags) {
    assert(flags == O_CLOEXEC);
    if (failure == "capex_temp_open") {
        errno = ENOSPC;
        return -1;
    }
    const std::string name = "/tmp/twrp-apex-" + std::to_string(next_fd);
    std::strcpy(path, name.c_str());
    assert(temporary_paths.insert(name).second);
    return fake_open(path, O_RDWR | O_CLOEXEC);
}
static int fake_unlink(const char* path) {
    const std::string name(path);
    if (name.find("/tmp/twrp-apex-") == 0) assert(temporary_paths.erase(name) == 1);
    extracted_payloads.erase(name);
    return 0;
}
static int32_t OpenArchive(const char* path, ZipArchiveHandle* handle) {
    archive_paths.emplace_back(path);
    if (failure == "archive_open") return -1;
    const std::string name(path);
    const bool compressed = name.size() >= 6 && name.compare(name.size() - 6, 6, ".capex") == 0;
    *handle = next_archive++;
    archives.emplace(*handle, Archive{name, -1, compressed});
    return 0;
}
static int32_t OpenArchiveFd(int fd, const char* path, ZipArchiveHandle* handle, bool own_fd) {
    assert(!own_fd && fds.count(fd) && original_fds.count(fd));
    if (failure == "capex_original_open") return -1;
    *handle = next_archive++;
    archives.emplace(*handle, Archive{path, fd, false});
    ++inner_opens;
    return 0;
}
static void CloseArchive(ZipArchiveHandle handle) {
    const int fd = archives.at(handle).fd;
    if (fd >= 0) assert(fds.count(fd));
    assert(archives.erase(handle) == 1);
}
static int32_t FindEntry(ZipArchiveHandle handle, const std::string& name, ZipEntry* entry) {
    const bool compressed = archives.at(handle).compressed;
    const bool found = compressed ? name == "original_apex" && failure != "capex_original_missing"
                                  : name == "apex_payload.img" && failure != "payload_missing";
    if (!found) return -1;
    entry->name = name;
    return 0;
}
static int32_t ExtractEntryToFile(ZipArchiveHandle handle, const ZipEntry* entry, int fd) {
    assert(archives.count(handle) && fds.count(fd));
    if (entry->name == "original_apex") {
        if (failure == "capex_original_extract") return -1;
        original_fds.insert(fd);
    } else {
        assert(entry->name == "apex_payload.img");
        if (failure == "payload_extract") return -1;
        extracted_payloads.insert(fds.at(fd));
    }
    return 0;
}
static off_t fake_lseek(int fd, off_t offset, int whence) {
    assert(fds.count(fd) == 1);
    assert(fds.at(fd).find("/tmp/") == 0);
    assert(extracted_payloads.count(fds.at(fd)));
    assert(offset == 0 && whence == SEEK_END);
    if (failure == "seek") {
        errno = EIO;
        return -1;
    }
    return failure == "empty" ? 0 : payload_size;
}
static int fake_ioctl(int fd, unsigned long request, ...) {
    assert(fds.count(fd) == 1);
    if (request == LOOP_CTL_GET_FREE) {
        assert(fds.at(fd) == "/dev/loop-control");
        if (failure == "get_free") {
            errno = ENOSPC;
            return -1;
        }
        return free_numbers.at(free_index++);
    }
    const int number = std::stoi(fds.at(fd).substr(std::strlen("/dev/block/loop")));
    assert(std::find(free_numbers.begin(), free_numbers.end(), number) != free_numbers.end());
    va_list args;
    va_start(args, request);
    if (request == LOOP_SET_FD) {
        const int payload_fd = va_arg(args, int);
        assert(fds.count(payload_fd) == 1);
        if (failure == "set_fd") {
            attached.insert(number); // A competing user owns this busy loop.
            va_end(args);
            errno = EBUSY;
            return -1;
        }
        assert(attached.insert(number).second);
    } else if (request == LOOP_CLR_FD) {
        assert(attached.erase(number) == 1);
        ++clears;
    } else if (request == LOOP_SET_STATUS64) {
        const auto* info = va_arg(args, const struct loop_info64*);
        assert(info->lo_offset == 0);
        assert(info->lo_sizelimit == payload_size);
        ++status_calls;
        if (failure == "status") {
            va_end(args);
            errno = EIO;
            return -1;
        }
    } else if ((request == BLKFLSBUF && failure == "flush") ||
               (request == LOOP_SET_BLOCK_SIZE && failure == "block_size")) {
        va_end(args);
        errno = EIO;
        return -1;
    }
    va_end(args);
    return 0;
}
static int fake_mknod(const char* path, mode_t, dev_t device) {
    const int number = std::stoi(std::string(path).substr(std::strlen("/dev/block/loop")));
    assert(major(device) == 7 && minor(device) == static_cast<unsigned int>(number));
    nodes.push_back(number);
    if (failure == "mknod") {
        errno = EACCES;
        return -1;
    }
    return 0;
}
static int fake_mkdir(const char* path, mode_t mode) {
    assert(mode == 0755);
    if (failure == "mkdir") {
        errno = EACCES;
        return -1;
    }
    if (directories.count(path) || regular_files.count(path)) {
        errno = EEXIST;
        return -1;
    }
    directories.insert(path);
    return 0;
}
static int fake_rmdir(const char* path) {
    assert(directories.erase(path) == 1);
    ++removes;
    return 0;
}
static int fake_mount(const char* device, const char* target, const char* type,
                      unsigned long flags, const void*) {
    assert(std::any_of(fds.begin(), fds.end(), [&](const auto& entry) {
        return entry.second == device;
    })); // The loop descriptor stays open through mount.
    assert(directories.count(target) || regular_files.count(target));
    assert(std::string(type) == "ext4" && flags == MS_RDONLY);
    ++mount_attempts;
    if (regular_files.count(target)) {
        errno = ENOTDIR;
        return -1;
    }
    if (failure == "mount" || failure == "existing_mount_failure") {
        errno = EIO;
        return -1;
    }
    mount_targets.emplace_back(target);
    return 0;
}

// The patched extraction and loop methods execute unchanged. Ownership wrappers,
// ZIP operations and syscalls are redirected to the checks above.
namespace android { namespace base {
class unique_fd {
public:
    explicit unique_fd(int fd) : fd_(fd) {}
    void reset(int fd) { if (fd_ >= 0) fake_close(fd_); fd_ = fd; }
    ~unique_fd() { if (fd_ >= 0) fake_close(fd_); }
    unique_fd(const unique_fd&) = delete;
    int get() const { return fd_; }
    operator int() const { return fd_; }
private:
    int fd_;
};
template <typename F> class ScopeGuard {
public:
    explicit ScopeGuard(F f) : f_(std::move(f)) {}
    ~ScopeGuard() { if (active_) f_(); }
    void Disable() { active_ = false; }
private:
    F f_;
    bool active_ = true;
};
template <typename F> ScopeGuard<F> make_scope_guard(F f) {
    return ScopeGuard<F>(std::move(f));
}
} }
namespace TWFunc {
static bool Path_Exists(const std::string&) {
    return failure != "missing_node" && failure != "mknod";
}
}
#define LOOP_CONTROL "/dev/loop-control"
#define LOOP_BLOCK_DEVICE_DIR "/dev/block/"
#define APEX_BASE "/apex/"
#define APEX_PAYLOAD "apex_payload.img"
#define LOGERR fake_log
#define LOGINFO fake_log
#define access fake_access
#define mkostemp fake_mkostemp
#define unlink fake_unlink
#define open fake_open
#define close fake_close
#define lseek fake_lseek
#define ioctl fake_ioctl
#define mknod fake_mknod
#define mkdir fake_mkdir
#define rmdir fake_rmdir
#define mount fake_mount
#define basename fake_basename
#define strlcpy fake_strlcpy
class twrpApex {
public:
    bool mountApexOnLoopbackDevices(std::vector<std::string> files);
    bool loadApexImage(std::string file, size_t number);
    std::string unzipImage(std::string file);
};
'''

MAIN = r'''
int main(int argc, char** argv) {
    assert(argc == 2);
    failure = argv[1];
    std::string first = capex_scenario() ? "com.android.media.swcodec.apex" :
                                           "com.android.apex.cts.shim.apex";
    if (failure == "suffix") first += ".img";
    const std::string existing_mount_dir = "/apex/com.android.apex.cts.shim";
    const bool existing_dir = failure == "existing_dir" || failure == "existing_mount_failure";
    if (existing_dir) directories.insert(existing_mount_dir);
    if (failure == "existing_file") regular_files.insert(existing_mount_dir);
    twrpApex apex;
    if (failure == "retry") {
        failure = "mount";
        assert(!apex.mountApexOnLoopbackDevices({first}));
        assert(fds.empty() && attached.empty() && directories.empty());
        assert(clears == 1 && removes == 1 && mount_attempts == 1);
        failure = "success";
        const bool retried = apex.mountApexOnLoopbackDevices({first});
        assert(retried && fds.empty());
        assert((attached == std::set<int>{11}));
        assert(free_index == 2 && status_calls == 2 && mount_attempts == 2);
        assert(clears == 1 && removes == 1);
        assert(mount_targets == std::vector<std::string>{existing_mount_dir});
        return 0;
    }
    const bool result = apex.mountApexOnLoopbackDevices(
        {first, "missing.apex", "com.android.test.apex.helper.apex"});
    assert(fds.empty() && archives.empty() && temporary_paths.empty());
    const bool success = failure == "success" || failure == "missing_node" ||
                         failure == "block_size" || failure == "suffix" || failure == "existing_dir" ||
                         failure == "capex" || failure == "prefer_apex";
    assert(result == success);
    if (success) {
        assert(free_index == 2 && status_calls == 2 && mount_attempts == 2);
        assert((attached == std::set<int>{7, 11}));
        assert(clears == 0 && removes == 0);
        const std::string expected = std::regex_replace(first, std::regex("\\.apex$"), "");
        assert(mount_targets.at(0) == "/apex/" + expected);
        assert(mount_targets.at(1) == "/apex/com.android.test.apex.helper");
        if (failure == "missing_node") assert(nodes == free_numbers);
        assert(inner_opens == (failure == "capex" ? 1 : 0));
        assert(archive_paths.at(0) == (failure == "capex" ? "com.android.media.swcodec.capex" : first));
    } else {
        const bool mount_failed = failure == "mount" || failure == "existing_mount_failure" ||
                                  failure == "existing_file";
        const bool bound = failure == "status" || failure == "flush" ||
                           failure == "mkdir" || mount_failed;
        assert(clears == (bound ? 1 : 0));
        assert(attached == (failure == "set_fd" ? std::set<int>{7} : std::set<int>{}));
        assert(directories == (existing_dir ? std::set<std::string>{existing_mount_dir} :
                                             std::set<std::string>{}));
        assert(mount_attempts == (mount_failed ? 1 : 0));
        assert(removes == (failure == "mount" ? 1 : 0));
    }
    return 0;
}
'''


class ApexPatchTests(unittest.TestCase):
    def test_pinned_upstream_and_patch_scope(self):
        before, _after = patch_sources()
        self.assertEqual(hashlib.sha256(before.encode()).hexdigest(), UPSTREAM_SHA256)
        self.assertNotIn(b"\r", PATCH.read_bytes())
        text = PATCH.read_text(encoding="utf-8")
        self.assertIn("Base-commit: " + CORE_REVISION, text)
        self.assertEqual(re.findall(r"^diff --git (.*)$", text, re.MULTILINE),
                         ["a/twrpApex.cpp b/twrpApex.cpp"])
        self.assertIn('revision="' + CORE_REVISION + '"', SYNC.read_text(encoding="utf-8"))

    def test_pinned_orangefox_patch_roundtrip_preserves_unmount(self):
        with tempfile.TemporaryDirectory() as directory:
            before, after = patch_sources()
            self.assertEqual(hashlib.sha256(before.encode()).hexdigest(), UPSTREAM_SHA256)
            target = Path(directory) / "twrpApex.cpp"
            target.write_bytes(before.encode())
            cmd = ["git", "-c", "core.autocrlf=false", "-C", directory]
            subprocess.run(cmd + ["init", "-q"], check=True)
            for options in ([], ["--reverse", "--check"]):
                subprocess.run(cmd + ["apply", *options, str(PATCH)], check=True)
                self.assertEqual(target.read_bytes(), after.encode())
            subprocess.run(cmd + ["apply", "--reverse", "--whitespace=nowarn", str(PATCH)], check=True)
            self.assertEqual(target.read_bytes(), before.encode())

    def test_existing_selection_and_modern_art_name(self):
        before, after = patch_sources()
        start = "bool twrpApex::loadApexImages()"
        end = "std::string twrpApex::unzipImage("
        selected = after[after.index(start):after.index(end)]
        added_art = '\tapexFiles.push_back(APEX_DIR "/com.android.art.apex");\n'
        self.assertIn(added_art, selected)
        self.assertEqual(before[before.index(start):before.index(end)], selected.replace(added_art, ""))
        self.assertIn('APEX_DIR "/com.android.apex.cts.shim.apex"', after)


@unittest.skipUnless(os.name == "posix" and shutil.which("c++"), "Linux C++17 compiler required")
class ApexRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="recovery-apex-cxx-")
        cls.addClassCleanup(cls.temporary.cleanup)
        root = Path(cls.temporary.name)
        cls.binary = root / "apex-test"
        source = root / "apex-test.cpp"
        source.write_text(HARNESS + image_methods(patch_sources()[1]) + MAIN, encoding="utf-8")
        subprocess.run(["c++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                        str(source), "-o", str(cls.binary)], check=True, capture_output=True, text=True)

    def run_scenario(self, name):
        result = subprocess.run([str(self.binary), name], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, name + "\n" + result.stdout + result.stderr)

    def test_nonsequential_loop_numbers_and_internal_apex_name(self):
        self.run_scenario("success")

    def test_compressed_apex_extracts_original_archive_and_normalizes_mount_name(self):
        self.run_scenario("capex")

    def test_uncompressed_apex_is_preferred_when_both_containers_exist(self):
        self.run_scenario("prefer_apex")

    def test_archive_failures_propagate_and_clean_up(self):
        for name in ("archive_open", "payload_missing", "payload_output", "payload_extract",
                     "capex_original_missing", "capex_temp_open", "capex_original_extract",
                     "capex_original_open"):
            with self.subTest(failure=name):
                self.run_scenario(name)

    def test_mknod_uses_allocated_minor(self):
        self.run_scenario("missing_node")

    def test_only_the_terminal_suffix_is_removed(self):
        self.run_scenario("suffix")

    def test_block_size_failure_retains_upstream_fallback(self):
        self.run_scenario("block_size")

    def test_existing_mount_directory_is_reusable(self):
        self.run_scenario("existing_dir")

    def test_existing_mount_directory_survives_mount_failure(self):
        self.run_scenario("existing_mount_failure")

    def test_existing_regular_file_is_preserved_and_mount_failure_propagates(self):
        self.run_scenario("existing_file")

    def test_retry_after_mount_failure_releases_the_old_loop_and_directory(self):
        self.run_scenario("retry")

    def test_failures_release_descriptors_and_owned_loop_associations(self):
        for name in ("control_open", "payload_open", "seek", "empty", "loop_open",
                     "get_free", "mknod", "set_fd", "status", "flush", "mkdir", "mount"):
            with self.subTest(failure=name):
                self.run_scenario(name)


@unittest.skipUnless(os.name == "posix" and shutil.which("bash") and shutil.which("git"),
                     "Linux bash and git required")
class ApexEntryPointTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="recovery-apex-entry-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.tools = root / "checkout/tools"
        (self.tools / "patches").mkdir(parents=True)
        for script in (SYNC, BUILD):
            shutil.copyfile(script, self.tools / script.name)
        for patch in PATCH.parent.glob("*.patch"):
            shutil.copyfile(patch, self.tools / "patches" / patch.name)
        self.source = root / "source"
        self.recovery = self.source / "bootable/recovery"
        self.recovery.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(self.recovery)], check=True, capture_output=True)
        self.apex_file = self.recovery / "twrpApex.cpp"
        self.apex_file.write_text(patch_sources()[0], encoding="utf-8")
        (self.recovery / "unrelated.txt").write_text("existing local edit\n", encoding="utf-8")
        self.f2fs = self.source / "external/f2fs-tools"
        self.f2fs.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(self.f2fs)], check=True, capture_output=True)
        self.f2fs_profile = self.f2fs / "checkpoint-profile"
        self.f2fs_profile.write_text("upstream\n", encoding="utf-8")
        # Keep these entry-point tests independent of the Android C build.
        (self.tools / "patches/orangefox-f2fs-tools.patch").write_text(
            "diff --git a/checkpoint-profile b/checkpoint-profile\n"
            "--- a/checkpoint-profile\n+++ b/checkpoint-profile\n"
            "@@ -1 +1 @@\n-upstream\n+huawei\n", encoding="utf-8")
        for name in ("bootable/recovery/orangefox.mk", "vendor/recovery/OrangeFox_A12.sh",
                     "vendor/twrp/config/common.mk"):
            fixture = self.source / name
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.touch()
        (self.source / "build").mkdir()
        (self.source / "build/envsetup.sh").write_text(
            'lunch() { [ "$1" = twrp_cetus-eng ]; }\n'
            'm() { [ "$1" = recoveryimage ]; printf "%s\\n" "$*" >> "$APEX_TEST_BUILD_LOG"; }\n',
            encoding="utf-8")
        self.build_log = root / "build.log"
        commands = root / "commands"
        commands.mkdir()
        # Exercise the complete entry scripts with real APEX git apply checks.
        # Other patch operations, network access and compilation are stubbed.
        wrappers = {
            "repo": "#!/bin/sh\nexit 0\n",
            "python3": "#!/bin/sh\nexit 0\n",
            "rsync": "#!/bin/sh\nexit 0\n",
            "patch": "#!/bin/sh\nexit 0\n",
            "git": '#!/bin/sh\ncase "$*" in\n'
                   '  *"submodule update"*) exit 0 ;;\n'
                   '  *"apply"*"orangefox-recovery-apex.patch"*) ;;\n'
                   '  *"apply"*"orangefox-f2fs-tools.patch"*) ;;\n'
                   '  *"apply --numstat"*) printf "1\\t1\\tpartition.cpp\\n"; exit 0 ;;\n'
                   '  *"apply"*) exit 0 ;;\n'
                   'esac\nexec ' + shlex.quote(shutil.which("git")) + ' "$@"\n',
        }
        for name, contents in wrappers.items():
            command = commands / name
            command.write_text(contents, encoding="utf-8")
            command.chmod(0o755)
        self.environment = dict(os.environ, PATH=str(commands) + os.pathsep + os.environ["PATH"],
                                APEX_TEST_BUILD_LOG=str(self.build_log))

    def run_entry_point(self, script):
        return subprocess.run(["bash", str(self.tools / script.name), str(self.source), "2"],
                              env=self.environment, capture_output=True, text=True)

    def test_normal_sync_applies_once_and_accepts_a_second_run(self):
        for _attempt in range(2):
            result = self.run_entry_point(SYNC)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(self.apex_file.read_text(encoding="utf-8"), patch_sources()[1])
            self.assertEqual((self.recovery / "unrelated.txt").read_text(encoding="utf-8"),
                             "existing local edit\n")

    def test_build_without_sync_applies_once_and_accepts_a_second_run(self):
        for attempt in range(2):
            result = self.run_entry_point(BUILD)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(self.apex_file.read_text(encoding="utf-8"), patch_sources()[1])
            self.assertEqual(self.build_log.read_text(encoding="utf-8").splitlines(),
                             ["recoveryimage -j2"] * (attempt + 1))
            self.assertEqual((self.recovery / "unrelated.txt").read_text(encoding="utf-8"),
                             "existing local edit\n")

    def test_build_accepts_sources_already_patched_by_sync(self):
        for script in (SYNC, BUILD, SYNC):
            with self.subTest(entry=script.name):
                result = self.run_entry_point(script)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(self.apex_file.read_text(encoding="utf-8"), patch_sources()[1])
        self.assertEqual(self.build_log.read_text(encoding="utf-8"), "recoveryimage -j2\n")

    def test_sync_applies_f2fs_profile_and_accepts_a_second_run(self):
        for _attempt in range(2):
            result = self.run_entry_point(SYNC)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(self.f2fs_profile.read_text(encoding="utf-8"), "huawei\n")

    def test_build_applies_f2fs_profile_and_accepts_a_second_run(self):
        for _attempt in range(2):
            result = self.run_entry_point(BUILD)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(self.f2fs_profile.read_text(encoding="utf-8"), "huawei\n")

    def test_conflicting_f2fs_profile_fails_before_compilation(self):
        self.f2fs_profile.write_text("existing local profile\n", encoding="utf-8")
        for script in (SYNC, BUILD):
            with self.subTest(entry=script.name):
                result = self.run_entry_point(script)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Huawei F2FS compatibility does not match", result.stderr)
                self.assertEqual(self.f2fs_profile.read_text(encoding="utf-8"),
                                 "existing local profile\n")
        self.assertFalse(self.build_log.exists())

    def test_non_fox_build_refused_before_apex_and_f2fs_mutation(self):
        (self.recovery / "orangefox.mk").unlink()
        result = self.run_entry_point(BUILD)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("requires OrangeFox R12.1", result.stderr)
        self.assertEqual(self.apex_file.read_text(encoding="utf-8"), patch_sources()[0])
        self.assertEqual(self.f2fs_profile.read_text(encoding="utf-8"), "upstream\n")
        self.assertFalse(self.build_log.exists())

    def test_conflicting_source_change_fails_without_overwriting_it(self):
        before, _after = patch_sources()
        edited = before.replace("off_t apex_size = lseek(fd, 0, SEEK_END);",
                                "off_t apex_size = 123; // existing local change")
        self.apex_file.write_text(edited, encoding="utf-8")
        for script in (SYNC, BUILD):
            with self.subTest(entry=script.name):
                result = self.run_entry_point(script)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("APEX fix does not match", result.stderr)
                self.assertEqual(self.apex_file.read_text(encoding="utf-8"), edited)
        self.assertFalse(self.build_log.exists())

    def test_conflicting_applied_change_fails_without_overwriting_it(self):
        _before, after = patch_sources()
        edited = after.replace("off_t apex_size = lseek(fd.get(), 0, SEEK_END);",
                               "off_t apex_size = 456; // existing local change")
        self.apex_file.write_text(edited, encoding="utf-8")
        for script in (SYNC, BUILD):
            with self.subTest(entry=script.name):
                result = self.run_entry_point(script)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("APEX fix does not match", result.stderr)
                self.assertEqual(self.apex_file.read_text(encoding="utf-8"), edited)
        self.assertFalse(self.build_log.exists())


if __name__ == "__main__":
    unittest.main()
