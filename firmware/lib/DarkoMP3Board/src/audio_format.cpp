// audio_format.cpp

// WAV header parsing, sample conversion to 16-bit, and duration and seek-position math.

#include "audio_format.h"

#include <cctype>
#include <cstring>

namespace darko {

namespace {

std::string lower(std::string s) {
    for (char& c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));

    return s;
}

bool at(const uint8_t* b, size_t n, size_t pos, const char* s) {
    const size_t len = std::strlen(s);

    return pos + len <= n && std::memcmp(b + pos, s, len) == 0;
}

uint32_t le16(const uint8_t* p) { return p[0] | (p[1] << 8); }
uint32_t le32(const uint8_t* p) { return p[0] | (p[1] << 8) | (p[2] << 16) | (static_cast<uint32_t>(p[3]) << 24); }

std::string hex(uint32_t v) {
    const char* d = "0123456789ABCDEF";
    std::string s = "0x";

    for (int i = 12; i >= 0; i -= 4)
        s += d[(v >> i) & 0xF];

    return s;
}

} // namespace

bool isAudioName(const std::string& path) {
    const size_t slash = path.find_last_of('/');
    const std::string name = lower(slash == std::string::npos ? path : path.substr(slash + 1));

    if (name.empty() || name[0] == '.')
        return false;

    auto ends = [&name](const char* ext) {
        const size_t l = std::strlen(ext);

        return name.size() > l && name.compare(name.size() - l, l, ext) == 0;
    };

    return ends(".wav") || ends(".wave");
}

bool parseWavHeader(const uint8_t* b, size_t n, PcmFormat& out, Error& err) {
    if (!at(b, n, 0, "RIFF") || !at(b, n, 8, "WAVE")) {
        err = Error(ErrorCode::NotWav);
        return false;
    }

    PcmFormat f;
    bool haveFmt = false;
    size_t pos = 12;

    while (pos + 8 <= n) {
        const uint32_t size = le32(b + pos + 4);

        if (at(b, n, pos, "fmt ")) {
            if (size < 16 || pos + 8 + 16 > n)
                break;

            const uint8_t* p = b + pos + 8;
            uint32_t tag = le16(p);

            if (tag == 0xFFFE && size >= 40 && pos + 8 + 26 <= n)
                tag = le16(p + 24); // EXTENSIBLE sub-format

            if (tag != 1) {
                err = Error(ErrorCode::CompressedWav, "format " + hex(tag));
                return false;
            }

            f.channels = static_cast<uint16_t>(le16(p + 2));
            f.sampleRate = le32(p + 4);
            f.bits = static_cast<uint16_t>(le16(p + 14));

            if (f.channels == 0 || f.sampleRate == 0 || (f.bits != 8 && f.bits != 16 && f.bits != 24 && f.bits != 32)) {
                err = Error(ErrorCode::UnsupportedWav,
                            std::to_string(f.bits) + "-bit, " + std::to_string(f.channels) + " ch");

                return false;
            }

            haveFmt = true;
        } else if (at(b, n, pos, "data")) {
            if (!haveFmt)
                break;

            f.dataOffset = static_cast<uint32_t>(pos + 8);
            f.dataBytes = size == 0xFFFFFFFFu ? 0 : size;
            out = f;

            return true;
        }

        pos += 8 + size + (size & 1);
    }

    err = Error(ErrorCode::DamagedWavHeader);

    return false;
}

void pcmFrameToS16(const uint8_t* p, const PcmFormat& f, int16_t* out) {
    const size_t bytes = (f.bits + 7) / 8;

    for (size_t c = 0; c < f.channels; c++, p += bytes) {
        if (bytes == 1) {
            out[c] = static_cast<int16_t>((static_cast<int>(p[0]) - 128) * 256);
            continue;
        }

        // The two most significant bytes are all a 16-bit output needs.
        out[c] = static_cast<int16_t>(static_cast<uint16_t>((p[bytes - 1] << 8) | p[bytes - 2]));
    }
}

uint32_t pcmDurationMs(const PcmFormat& f) {
    const uint32_t fb = f.frameBytes();

    if (fb == 0 || f.sampleRate == 0)
        return 0;

    return static_cast<uint32_t>(static_cast<uint64_t>(f.dataBytes / fb) * 1000 / f.sampleRate);
}

uint32_t pcmByteOffsetForMs(const PcmFormat& f, uint32_t ms) {
    const uint32_t fb = f.frameBytes();
    uint64_t bytes = static_cast<uint64_t>(ms) * f.sampleRate / 1000 * fb;

    if (f.dataBytes && bytes > f.dataBytes)
        bytes = f.dataBytes - f.dataBytes % (fb ? fb : 1);

    return static_cast<uint32_t>(f.dataOffset + bytes);
}

} // namespace darko
