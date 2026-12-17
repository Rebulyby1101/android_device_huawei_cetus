// SPDX-License-Identifier: Apache-2.0
#ifndef CETUS_RECOVERY_AVB_H_
#define CETUS_RECOVERY_AVB_H_

#include <libavb/libavb.h>
#include <openssl/evp.h>

#include <array>
#include <cerrno>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <fcntl.h>
#include <memory>
#include <new>
#include <string>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>

namespace cetus_recovery_avb_detail {

inline uint32_t ReadLe32(const uint8_t* bytes) {
    return static_cast<uint32_t>(bytes[0]) |
           (static_cast<uint32_t>(bytes[1]) << 8) |
           (static_cast<uint32_t>(bytes[2]) << 16) |
           (static_cast<uint32_t>(bytes[3]) << 24);
}

inline bool IsZero(const uint8_t* bytes, size_t size) {
    for (size_t i = 0; i < size; ++i) {
        if (bytes[i] != 0) {
            return false;
        }
    }
    return true;
}

// Validate LZ4 block tokens and back-reference bounds without allocating the
// decompressed ramdisk. Legacy blocks have independent 8 MiB output windows.
inline bool IsValidLegacyLz4(const uint8_t* bytes, size_t size) {
    constexpr size_t kBlockSize = 8 * 1024 * 1024;
    constexpr size_t kCompressedBound = kBlockSize + kBlockSize / 255 + 16;
    if (size < 9 || ReadLe32(bytes) != 0x184c2102U) {
        return false;
    }
    size_t position = 4;
    while (position < size) {
        if (size - position < 4) {
            return false;
        }
        const uint32_t block_size = ReadLe32(bytes + position);
        position += 4;
        if (block_size == 0 || block_size > kCompressedBound ||
            block_size > size - position) {
            return false;
        }
        const size_t block_end = position + block_size;
        size_t produced = 0;
        bool ended_with_literals = false;
        while (position < block_end) {
            const uint8_t token = bytes[position++];
            size_t literal_size = token >> 4;
            if (literal_size == 15) {
                uint8_t extension;
                do {
                    if (position == block_end) {
                        return false;
                    }
                    extension = bytes[position++];
                    if (extension > kBlockSize - literal_size) {
                        return false;
                    }
                    literal_size += extension;
                } while (extension == 255);
            }
            if (literal_size > block_end - position ||
                literal_size > kBlockSize - produced) {
                return false;
            }
            position += literal_size;
            produced += literal_size;
            if (position == block_end) {
                // LZ4 requires the last five input bytes to be literals, except
                // for short blocks consisting entirely of literals.
                if (literal_size < 5 && produced != literal_size) {
                    return false;
                }
                ended_with_literals = true;
                break;
            }
            if (block_end - position < 2) {
                return false;
            }
            const size_t distance = bytes[position] |
                                    (static_cast<size_t>(bytes[position + 1]) << 8);
            position += 2;
            if (distance == 0 || distance > produced) {
                return false;
            }
            size_t match_size = (token & 15) + 4;
            if ((token & 15) == 15) {
                uint8_t extension;
                do {
                    if (position == block_end) {
                        return false;
                    }
                    extension = bytes[position++];
                    if (extension > kBlockSize - match_size) {
                        return false;
                    }
                    match_size += extension;
                } while (extension == 255);
            }
            if (match_size > kBlockSize - produced) {
                return false;
            }
            produced += match_size;
        }
        if (!ended_with_literals || produced == 0) {
            return false;
        }
    }
    return true;
}

}  // namespace cetus_recovery_avb_detail

// Repair unsigned AVB metadata after magiskboot repacks Cetus' split recovery.
// The caller must flash only on success and retain its input on failure.
inline bool CetusUpdateRecoveryRamdiskAvb(const std::string& path,
                                         std::string& error) {
    using cetus_recovery_avb_detail::IsValidLegacyLz4;
    using cetus_recovery_avb_detail::IsZero;
    using cetus_recovery_avb_detail::ReadLe32;
    constexpr size_t kPartitionSize = 41943040;
    constexpr size_t kPageSize = 4096;
    constexpr size_t kFooterOffset = kPartitionSize - AVB_FOOTER_SIZE;
    constexpr char kPartitionName[] = "recovery_ramdisk";
    constexpr uint8_t kHashAlgorithm[32] = {'s', 'h', 'a', '2', '5', '6'};
    constexpr size_t kDigestSize = 32;

    error.clear();
    const auto fail = [&error](const std::string& message) {
        error = message;
        return false;
    };
    if (path.empty() || path.find('\0') != std::string::npos) {
        return fail("Invalid recovery_ramdisk image path");
    }
    struct stat path_stat;
    if (lstat(path.c_str(), &path_stat) != 0) {
        return fail(std::string("Cannot stat recovery_ramdisk image: ") + strerror(errno));
    }
    if (!S_ISREG(path_stat.st_mode)) {
        return fail("recovery_ramdisk image must be a regular file");
    }
    const int fd = open(path.c_str(), O_RDWR | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) {
        return fail(std::string("Cannot open recovery_ramdisk image: ") + strerror(errno));
    }
    struct ScopedFile {
        int fd;
        ~ScopedFile() { close(fd); }
    } file = {fd};
    if (flock(fd, LOCK_EX | LOCK_NB) != 0) {
        return fail(std::string("Cannot lock recovery_ramdisk image: ") + strerror(errno));
    }
    struct stat initial_stat;
    if (fstat(fd, &initial_stat) != 0) {
        return fail(std::string("Cannot inspect recovery_ramdisk image: ") + strerror(errno));
    }
    if (!S_ISREG(initial_stat.st_mode) || initial_stat.st_dev != path_stat.st_dev ||
        initial_stat.st_ino != path_stat.st_ino) {
        return fail("recovery_ramdisk image changed while opening");
    }
    if (initial_stat.st_size != static_cast<off_t>(kPartitionSize)) {
        return fail("recovery_ramdisk image must be exactly 41943040 bytes");
    }
    const auto read_exact = [fd, &error](uint8_t* bytes, size_t size, size_t offset) {
        size_t done = 0;
        while (done < size) {
            const ssize_t count = pread(fd, bytes + done, size - done,
                                        static_cast<off_t>(offset + done));
            if (count < 0 && errno == EINTR) {
                continue;
            }
            if (count <= 0) {
                error = count == 0 ? "Unexpected end of recovery_ramdisk image" :
                        std::string("Cannot read recovery_ramdisk image: ") + strerror(errno);
                return false;
            }
            done += static_cast<size_t>(count);
        }
        return true;
    };
    std::unique_ptr<uint8_t[]> image(new (std::nothrow) uint8_t[kPartitionSize]);
    if (!image) {
        return fail("Cannot allocate recovery_ramdisk image buffer");
    }
    if (!read_exact(image.get(), kPartitionSize, 0)) {
        return false;
    }
    const uint8_t* boot = image.get();
    if (memcmp(boot, "ANDROID!", 8) != 0 || ReadLe32(boot + 40) != 4 ||
        ReadLe32(boot + 20) != 1584 || !IsZero(boot + 24, 16)) {
        return fail("Expected an Android boot v4 header of size 1584");
    }
    if (ReadLe32(boot + 8) != 0) {
        return fail("Cetus recovery_ramdisk must not contain a kernel");
    }
    if (ReadLe32(boot + 1580) != 0) {
        return fail("Boot v4 signature requires regeneration after ramdisk repacking");
    }
    const uint64_t ramdisk_size = ReadLe32(boot + 12);
    if (ramdisk_size < 9 || ramdisk_size > kFooterOffset - kPageSize) {
        return fail("Boot v4 ramdisk size is empty or exceeds recovery_ramdisk capacity");
    }
    // Promote before rounding so a malicious uint32_t length cannot wrap.
    const size_t body_size = kPageSize +
            static_cast<size_t>((ramdisk_size + kPageSize - 1) & ~(uint64_t(kPageSize) - 1));
    if (body_size > kFooterOffset) {
        return fail("Aligned boot v4 body overlaps the AVB footer");
    }
    if (!IsValidLegacyLz4(boot + kPageSize, static_cast<size_t>(ramdisk_size))) {
        return fail("Invalid or truncated legacy LZ4 recovery ramdisk");
    }

    AvbFooter raw_footer;
    AvbFooter footer;
    memcpy(&raw_footer, boot + kFooterOffset, sizeof(raw_footer));
    if (!avb_footer_validate_and_byteswap(&raw_footer, &footer) ||
        footer.version_major != AVB_FOOTER_VERSION_MAJOR ||
        footer.version_minor != AVB_FOOTER_VERSION_MINOR ||
        !IsZero(footer.reserved, sizeof(footer.reserved))) {
        return fail("Invalid or unsupported AVB footer");
    }
    if (footer.vbmeta_offset < body_size || footer.vbmeta_offset > kFooterOffset ||
        footer.vbmeta_offset % kPageSize != 0 ||
        footer.vbmeta_size < AVB_VBMETA_IMAGE_HEADER_SIZE ||
        footer.vbmeta_size > kFooterOffset - footer.vbmeta_offset ||
        footer.original_image_size <= kPageSize ||
        footer.original_image_size > footer.vbmeta_offset) {
        return fail("AVB footer ranges overlap the boot v4 body or exceed the image");
    }
    const size_t vbmeta_offset = static_cast<size_t>(footer.vbmeta_offset);
    const size_t vbmeta_size = static_cast<size_t>(footer.vbmeta_size);
    const size_t ramdisk_end = kPageSize + static_cast<size_t>(ramdisk_size);
    // Footer lengths and descriptor lengths can be stale independently. The
    // boot header determines the new body, with only zero padding before AVB.
    if (!IsZero(boot + ramdisk_end, vbmeta_offset - ramdisk_end)) {
        return fail("Nonzero data between the recovery ramdisk and AVB metadata");
    }
    uint8_t* vbmeta = image.get() + vbmeta_offset;
    const AvbVBMetaVerifyResult verification =
            avb_vbmeta_image_verify(vbmeta, vbmeta_size, nullptr, nullptr);
    AvbVBMetaImageHeader raw_header;
    AvbVBMetaImageHeader header;
    memcpy(&raw_header, vbmeta, sizeof(raw_header));
    avb_vbmeta_image_header_to_host_byte_order(&raw_header, &header);
    if (header.algorithm_type != AVB_ALGORITHM_TYPE_NONE) {
        return fail("Signed vbmeta requires the matching private key to update recovery_ramdisk");
    }
    if (verification != AVB_VBMETA_VERIFY_RESULT_OK_NOT_SIGNED) {
        return fail(std::string("Invalid AVB vbmeta: ") +
                    avb_vbmeta_verify_result_to_string(verification));
    }
    if (header.authentication_data_block_size != 0 || header.hash_size != 0 ||
        header.signature_size != 0 || header.public_key_size != 0 ||
        header.public_key_metadata_size != 0 ||
        header.auxiliary_data_block_size != vbmeta_size - sizeof(header) ||
        !IsZero(header.reserved, sizeof(header.reserved))) {
        return fail("AVB NONE vbmeta contains authentication data or inconsistent block sizes");
    }
    if (header.descriptors_offset > header.auxiliary_data_block_size ||
        header.descriptors_size > header.auxiliary_data_block_size - header.descriptors_offset ||
        header.descriptors_offset % 8 != 0 || header.descriptors_size % 8 != 0) {
        return fail("AVB descriptor array is misaligned or outside the auxiliary block");
    }
    size_t position = sizeof(header) + static_cast<size_t>(header.descriptors_offset);
    const size_t descriptors_end = position + static_cast<size_t>(header.descriptors_size);
    size_t target_offset = 0;
    AvbHashDescriptor target = {};
    while (position < descriptors_end) {
        if (descriptors_end - position < sizeof(AvbDescriptor)) {
            return fail("Truncated AVB descriptor header");
        }
        AvbDescriptor raw_descriptor;
        AvbDescriptor descriptor;
        memcpy(&raw_descriptor, vbmeta + position, sizeof(raw_descriptor));
        if (!avb_descriptor_validate_and_byteswap(&raw_descriptor, &descriptor) ||
            descriptor.num_bytes_following > descriptors_end - position - sizeof(descriptor)) {
            return fail("AVB descriptor length exceeds its array");
        }
        const size_t descriptor_size = sizeof(descriptor) +
                static_cast<size_t>(descriptor.num_bytes_following);
        if (descriptor.tag == AVB_DESCRIPTOR_TAG_HASH) {
            if (descriptor_size < sizeof(AvbHashDescriptor)) {
                return fail("Truncated AVB hash descriptor");
            }
            AvbHashDescriptor raw_hash;
            AvbHashDescriptor hash;
            memcpy(&raw_hash, vbmeta + position, sizeof(raw_hash));
            if (!avb_hash_descriptor_validate_and_byteswap(&raw_hash, &hash)) {
                return fail("Invalid AVB hash descriptor field ranges");
            }
            const uint8_t* name = vbmeta + position + sizeof(hash);
            if (hash.partition_name_len == sizeof(kPartitionName) - 1 &&
                memcmp(name, kPartitionName, sizeof(kPartitionName) - 1) == 0) {
                if (target_offset != 0) {
                    return fail("Duplicate recovery_ramdisk AVB hash descriptors");
                }
                if (memcmp(hash.hash_algorithm, kHashAlgorithm, sizeof(kHashAlgorithm)) != 0 ||
                    hash.digest_len != kDigestSize ||
                    (hash.flags & ~uint32_t(AVB_HASH_DESCRIPTOR_FLAGS_DO_NOT_USE_AB)) != 0 ||
                    !IsZero(hash.reserved, sizeof(hash.reserved))) {
                    return fail("Expected a recovery_ramdisk sha256 AVB hash descriptor");
                }
                // Repacking can move vbmeta below the OLD image_size when the
                // ramdisk shrinks. Never use that stale length as a read bound.
                if (hash.image_size <= kPageSize || hash.image_size > kFooterOffset) {
                    return fail("Stored recovery_ramdisk AVB image_size is outside the partition");
                }
                target_offset = position;
                target = hash;
            }
        }
        position += descriptor_size;
    }
    if (target_offset == 0) {
        return fail("Missing recovery_ramdisk AVB hash descriptor");
    }
    const size_t salt_offset = target_offset + sizeof(target) + target.partition_name_len;
    const size_t digest_offset = salt_offset + target.salt_len;
    std::unique_ptr<EVP_MD_CTX, decltype(&EVP_MD_CTX_free)> digest_context(
            EVP_MD_CTX_new(), EVP_MD_CTX_free);
    if (!digest_context) {
        return fail("Cannot allocate SHA-256 context");
    }
    std::array<uint8_t, EVP_MAX_MD_SIZE> digest = {};
    unsigned int digest_size = 0;
    if (EVP_DigestInit_ex(digest_context.get(), EVP_sha256(), nullptr) != 1 ||
        EVP_DigestUpdate(digest_context.get(), vbmeta + salt_offset, target.salt_len) != 1 ||
        EVP_DigestUpdate(digest_context.get(), boot, body_size) != 1 ||
        EVP_DigestFinal_ex(digest_context.get(), digest.data(), &digest_size) != 1 ||
        digest_size != kDigestSize) {
        return fail("Cannot compute recovery_ramdisk salt+image SHA-256");
    }

    const size_t tail_size = kPartitionSize - vbmeta_offset;
    std::unique_ptr<uint8_t[]> original_tail(new (std::nothrow) uint8_t[tail_size]);
    if (!original_tail) {
        return fail("Cannot allocate AVB metadata backup");
    }
    memcpy(original_tail.get(), vbmeta, tail_size);
    const uint64_t encoded_size = avb_htobe64(static_cast<uint64_t>(body_size));
    memcpy(vbmeta + target_offset + offsetof(AvbHashDescriptor, image_size),
           &encoded_size, sizeof(encoded_size));
    memcpy(vbmeta + digest_offset, digest.data(), kDigestSize);
    memcpy(image.get() + kFooterOffset + offsetof(AvbFooter, original_image_size),
           &encoded_size, sizeof(encoded_size));
    if (avb_vbmeta_image_verify(vbmeta, vbmeta_size, nullptr, nullptr) !=
        AVB_VBMETA_VERIFY_RESULT_OK_NOT_SIGNED) {
        return fail("Updated AVB metadata failed libavb verification");
    }
    struct stat final_stat;
    struct stat final_path_stat;
    if (fstat(fd, &final_stat) != 0 || lstat(path.c_str(), &final_path_stat) != 0) {
        return fail(std::string("Cannot recheck recovery_ramdisk image: ") + strerror(errno));
    }
    if (final_stat.st_size != initial_stat.st_size ||
        final_stat.st_mtim.tv_sec != initial_stat.st_mtim.tv_sec ||
        final_stat.st_mtim.tv_nsec != initial_stat.st_mtim.tv_nsec ||
        final_stat.st_ctim.tv_sec != initial_stat.st_ctim.tv_sec ||
        final_stat.st_ctim.tv_nsec != initial_stat.st_ctim.tv_nsec ||
        final_path_stat.st_dev != initial_stat.st_dev ||
        final_path_stat.st_ino != initial_stat.st_ino) {
        return fail("recovery_ramdisk image changed during AVB validation");
    }
    // Everything above is read-only. Write only the saved metadata tail so the
    // boot payload, unrelated descriptors, salt, and padding remain identical.
    const auto write_tail = [fd, vbmeta_offset](const uint8_t* bytes, size_t size) {
        size_t done = 0;
        while (done < size) {
            const ssize_t count = pwrite(fd, bytes + done, size - done,
                                         static_cast<off_t>(vbmeta_offset + done));
            if (count < 0 && errno == EINTR) {
                continue;
            }
            if (count <= 0) {
                if (count == 0) {
                    errno = EIO;
                }
                return false;
            }
            done += static_cast<size_t>(count);
        }
        return true;
    };
    const auto sync_file = [fd]() {
        int result;
        do {
            result = fsync(fd);
        } while (result != 0 && errno == EINTR);
        return result == 0;
    };
    if (memcmp(original_tail.get(), vbmeta, tail_size) == 0) {
        return sync_file() || fail(std::string("Cannot fsync recovery_ramdisk image: ") +
                                  strerror(errno));
    }
    const bool written = write_tail(vbmeta, tail_size);
    if (written && sync_file()) {
        return true;
    }
    const int write_error = errno;
    error = std::string(written ? "Cannot fsync updated AVB metadata: " :
                                  "Cannot write updated AVB metadata: ") + strerror(write_error);
    const bool restored = write_tail(original_tail.get(), tail_size);
    const bool restore_synced = sync_file();
    if (!restored || !restore_synced) {
        error += "; restoring original AVB metadata also failed";
    } else {
        error += "; original AVB metadata restored";
    }
    return false;
}

#endif  // CETUS_RECOVERY_AVB_H_
