// track.h

// One .wav file in the card root: its name, length, alphabetical index and per-track setting overrides.

#pragma once

#include <cstdint>
#include <string>

#include "track_settings.h"

namespace darko {

struct Track {
    std::string name;       // file name in the card root
    TrackSettings settings; // overrides; none = global settings
    uint32_t lengthMs = 0;  // ms; 0 = not known yet
    int index = -1;         // alphabetical position, 0-based
};

} // namespace darko
