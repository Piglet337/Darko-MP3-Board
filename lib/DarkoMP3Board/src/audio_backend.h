// audio_backend.h

/* Interface between the player logic and the audio hardware: the ESP32 backend on the board, a fake in
 * the unit tests. */

#pragma once

#include <cstdint>
#include <string>

#include "error.h"
#include "speaker_layout.h"

namespace darko {

/* What the player controller needs from the audio hardware. The ESP32
 * implementation decodes from the SD card; tests use a fake. */
class AudioBackend {
public:
    virtual ~AudioBackend() = default;

    virtual bool open(const std::string& track) = 0; // start from the beginning
    virtual void close() = 0;
    virtual bool update() = 0; // keep decoding; false once the track has ended
    virtual void setPaused(bool paused) = 0;
    virtual bool seekMs(uint32_t ms) = 0;
    virtual uint32_t positionMs() const = 0;
    virtual uint32_t durationMs() const = 0;            // 0 if unknown
    virtual void setVolume(float percent) = 0;          // 0-100
    virtual void setSpeed(float factor) = 0;            // 1.0 = normal
    virtual void setLayout(Layout layout) = 0;          // mono or stereo speaker output
    virtual Error lastError() const { return Error(); } // why open() failed
};

} // namespace darko
