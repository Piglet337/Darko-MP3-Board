// esp32_backend.cpp

// ESP32 audio backend: I2S setup, WAV reading, volume, mono/stereo, speed and seeking.

#include "esp32_backend.h"

#include <Arduino.h>
#include <driver/i2s.h>

namespace {
const i2s_port_t kPort = I2S_NUM_0;
const size_t kBlockFrames = 256;
} // namespace

darko::Error Esp32SdBackend::begin(int bclk, int lrc, int dout, float maxGain) {
    maxGain_ = maxGain;
    i2s_config_t cfg = {};
    cfg.mode = static_cast<i2s_mode_t>(I2S_MODE_MASTER | I2S_MODE_TX);
    cfg.sample_rate = 44100;
    cfg.bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT;
    cfg.channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT;
    cfg.communication_format = I2S_COMM_FORMAT_STAND_I2S;
    cfg.dma_buf_count = 8;
    cfg.dma_buf_len = 256;
    cfg.tx_desc_auto_clear = true; // silence, not a repeating buffer, if we fall behind

    const esp_err_t installed = i2s_driver_install(kPort, &cfg, 0, nullptr);

    if (installed != ESP_OK)
        return darko::Error(darko::ErrorCode::AudioDriverFailed, esp_err_to_name(installed));

    i2s_pin_config_t pins = {};
    pins.mck_io_num = I2S_PIN_NO_CHANGE;
    pins.bck_io_num = bclk;
    pins.ws_io_num = lrc;
    pins.data_out_num = dout;
    pins.data_in_num = I2S_PIN_NO_CHANGE;

    i2s_set_pin(kPort, &pins);
    i2s_zero_dma_buffer(kPort);

    return darko::Error();
}

bool Esp32SdBackend::open(const std::string& track) {
    close();

    error_ = darko::Error();

    file_ = SD.open(("/" + track).c_str());

    if (!file_) {
        error_ = darko::Error(darko::ErrorCode::FileOpenFailed);
        return false;
    }

    std::vector<uint8_t> head(4096);
    const size_t n = file_.read(head.data(), head.size());

    if (!darko::parseWavHeader(head.data(), n, fmt_, error_)) {
        file_.close();
        return false;
    }

    const uint32_t size = file_.size();
    const uint32_t available = size > fmt_.dataOffset ? size - fmt_.dataOffset : 0;

    if (fmt_.dataBytes == 0 || fmt_.dataBytes > available)
        fmt_.dataBytes = available;

    dataEnd_ = fmt_.dataOffset + fmt_.dataBytes;

    file_.seek(fmt_.dataOffset);

    mix_ = darko::makeMix(fmt_.channels, darko::Layout::Stereo);

    raw_.resize(fmt_.frameBytes() * kBlockFrames);
    pcm_.resize(static_cast<size_t>(fmt_.channels) * kBlockFrames);
    out_.resize(2 * kBlockFrames);

    outPos_ = 0;
    outLen_ = 0;
    baseMs_ = 0;
    framesOut_ = 0;
    paused_ = false;
    open_ = true;

    applyRate();
    Serial.printf("[audio] %s: %u Hz, %u-bit, %u ch, %u ms\n", track.c_str(), (unsigned)fmt_.sampleRate,
                  (unsigned)fmt_.bits, (unsigned)fmt_.channels, (unsigned)durationMs());

    return true;
}

void Esp32SdBackend::close() {
    if (file_)
        file_.close();

    open_ = false;
    paused_ = false;
    outPos_ = 0;
    outLen_ = 0;

    i2s_zero_dma_buffer(kPort);
}

size_t Esp32SdBackend::fillBlock() {
    const uint32_t fb = fmt_.frameBytes();
    const uint32_t pos = file_.position();

    if (pos >= dataEnd_)
        return 0;

    size_t frames = (dataEnd_ - pos) / fb;

    if (frames > kBlockFrames)
        frames = kBlockFrames;

    frames = file_.read(raw_.data(), frames * fb) / fb;

    const int32_t gainQ12 = static_cast<int32_t>(gain_ * 4096.0f + 0.5f);

    for (size_t f = 0; f < frames; f++) {
        int16_t* src = &pcm_[f * fmt_.channels];
        int16_t stereo[2];

        darko::pcmFrameToS16(&raw_[f * fb], fmt_, src);
        darko::mixFrame(mix_, src, stereo);

        if (mono_)
            stereo[0] = stereo[1] = static_cast<int16_t>((static_cast<int32_t>(stereo[0]) + stereo[1]) / 2);
        for (int c = 0; c < 2; c++) {
            int32_t v = (static_cast<int32_t>(stereo[c]) * gainQ12) >> 12;

            out_[f * 2 + c] = static_cast<int16_t>(v > 32767 ? 32767 : v < -32768 ? -32768 : v);
        }
    }

    return frames;
}

bool Esp32SdBackend::update() {
    if (!open_)
        return false;
    if (paused_)
        return true;

    for (;;) {
        if (outPos_ < outLen_) {
            size_t written = 0;

            i2s_write(kPort, reinterpret_cast<const uint8_t*>(out_.data()) + outPos_, outLen_ - outPos_, &written, 0);

            outPos_ += written;
            framesOut_ += written / 4;

            if (outPos_ < outLen_)
                return true; // DMA buffers full: come back on the next loop
        }

        const size_t frames = fillBlock();

        if (frames == 0)
            return false; // end of track

        outPos_ = 0;
        outLen_ = frames * 4;
    }
}

void Esp32SdBackend::setPaused(bool paused) {
    paused_ = paused;

    if (paused)
        i2s_zero_dma_buffer(kPort);
}

bool Esp32SdBackend::seekMs(uint32_t ms) {
    if (!open_)
        return false;

    const uint32_t offset = darko::pcmByteOffsetForMs(fmt_, ms);

    if (offset >= dataEnd_ || !file_.seek(offset))
        return false;

    outPos_ = 0;
    outLen_ = 0;
    baseMs_ = ms;
    framesOut_ = 0;

    return true;
}

uint32_t Esp32SdBackend::positionMs() const {
    if (!open_ || fmt_.sampleRate == 0)
        return baseMs_;

    return baseMs_ + static_cast<uint32_t>(framesOut_ * 1000 / fmt_.sampleRate);
}

uint32_t Esp32SdBackend::durationMs() const { return open_ ? darko::pcmDurationMs(fmt_) : 0; }

void Esp32SdBackend::setVolume(float percent) { gain_ = percent / 100.0f * maxGain_; }

void Esp32SdBackend::setSpeed(float factor) {
    // Restart position counting so earlier frames keep their own rate.
    baseMs_ = positionMs();
    framesOut_ = 0;
    speed_ = factor;

    applyRate();
}

void Esp32SdBackend::applyRate() {
    if (!open_)
        return;

    i2s_set_sample_rates(kPort, static_cast<uint32_t>(fmt_.sampleRate * speed_ + 0.5f));
}
