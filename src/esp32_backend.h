// esp32_backend.h

// ESP32 audio backend: plays WAV files from the SD card through the I2S driver to the MAX98357A amps.

#pragma once

#include <SD.h>

#include <string>
#include <vector>

#include "audio_backend.h"
#include "audio_format.h"
#include "speaker_layout.h"

/* Plays WAV files from the SD card root through MAX98357A amps on I2S0.
 * Speed changes the I2S sample rate (pitch changes with speed); volume and
 * mono/stereo are applied to the samples before they are written. */
class Esp32SdBackend : public darko::AudioBackend {
public:
    darko::Error begin(int bclk, int lrc, int dout, float maxGain); // AudioDriverFailed if I2S won't start

    bool open(const std::string& track) override;
    void close() override;
    bool update() override;
    void setPaused(bool paused) override;
    bool seekMs(uint32_t ms) override;
    uint32_t positionMs() const override;
    uint32_t durationMs() const override;
    void setVolume(float percent) override;
    void setSpeed(float factor) override;
    void setLayout(darko::Layout layout) override { mono_ = layout == darko::Layout::Mono; }
    darko::Error lastError() const override { return error_; }

private:
    size_t fillBlock(); // reads, converts and mixes the next block into out_; 0 at the end
    void applyRate();

    File file_;
    bool open_ = false;
    darko::PcmFormat fmt_;
    uint32_t dataEnd_ = 0; // file offset, bytes
    darko::MixMatrix mix_;

    std::vector<uint8_t> raw_;
    std::vector<int16_t> pcm_; // one block, source channels
    std::vector<int16_t> out_; // one block, stereo, ready for I2S
    size_t outPos_ = 0;        // bytes
    size_t outLen_ = 0;        // bytes

    float maxGain_ = 1.0f; // x (linear gain)
    float gain_ = 0.25f;   // x (linear gain)
    float speed_ = 1.0f;   // x (playback rate)
    bool paused_ = false;
    bool mono_ = false;
    uint32_t baseMs_ = 0;    // ms, position when frame counting (re)started
    uint64_t framesOut_ = 0; // frames, handed to I2S since then
    darko::Error error_;
};
