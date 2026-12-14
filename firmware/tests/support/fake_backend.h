// fake_backend.h

// Records what the player controller asks of the audio hardware.

#pragma once

#include <set>
#include <string>
#include <vector>

#include "audio_backend.h"

struct FakeBackend : darko::AudioBackend {
    std::vector<std::string> opened;
    std::set<std::string> unplayable; // open() fails for these
    std::vector<uint32_t> seeks;
    darko::Layout layout = darko::Layout::Stereo;
    uint32_t pos = 0;   // ms
    uint32_t dur = 0;   // ms
    float volume = -1;  // %
    float speed = -1;   // x
    int closes = 0;     // calls
    int layoutSets = 0; // calls
    bool paused = false;
    bool ended = false;
    bool openOk = true;

    bool open(const std::string& t) override {
        opened.push_back(t);

        pos = 0;
        ended = false;
        paused = false;

        return openOk && !unplayable.count(t);
    }
    darko::Error lastError() const override { return darko::Error(darko::ErrorCode::UnsupportedWav); }
    void close() override { closes++; }
    bool update() override { return !ended; }
    void setPaused(bool p) override { paused = p; }
    bool seekMs(uint32_t ms) override {
        seeks.push_back(ms);

        pos = ms;

        return true;
    }
    uint32_t positionMs() const override { return pos; }
    uint32_t durationMs() const override { return dur; }
    void setVolume(float v) override { volume = v; }
    void setSpeed(float s) override { speed = s; }
    void setLayout(darko::Layout l) override {
        layout = l;

        layoutSets++;
    }
};
