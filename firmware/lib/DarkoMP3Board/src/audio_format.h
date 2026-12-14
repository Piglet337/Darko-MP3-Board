// audio_format.h

// WAV: the only audio format this board plays.

#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

#include "error.h"

namespace darko {

// Visible files ending in .wav or .wave (macOS "._" files excluded).
bool isAudioName(const std::string& name);

struct PcmFormat {
    uint32_t sampleRate = 44100; // Hz
    uint32_t dataOffset = 0;     // bytes, file offset of the first sample
    uint32_t dataBytes = 0;      // bytes, 0 = until end of file
    uint16_t channels = 2;       // channels
    uint16_t bits = 16;          // bits per sample: 8 (unsigned), 16, 24 or 32 (signed), little-endian

    uint32_t frameBytes() const { return channels * ((bits + 7) / 8); }
};

/* Parses a RIFF/WAVE header (PCM or WAVE_FORMAT_EXTENSIBLE PCM). On failure
 * `err` says why, e.g. a compressed WAV. */
bool parseWavHeader(const uint8_t* b, size_t n, PcmFormat& out, Error& err);

// One frame (channels samples) -> int16 per channel.
void pcmFrameToS16(const uint8_t* frame, const PcmFormat& f, int16_t* out);

uint32_t pcmDurationMs(const PcmFormat& f);
uint32_t pcmByteOffsetForMs(const PcmFormat& f, uint32_t ms); // frame-aligned

} // namespace darko
