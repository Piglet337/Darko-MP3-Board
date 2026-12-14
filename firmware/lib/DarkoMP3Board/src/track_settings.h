// track_settings.h

// Per-track overrides for volume, speed and skip amount, and the tracks.ini file they are read from.

#pragma once

#include <map>
#include <string>
#include <vector>

#include "error.h"
#include "opt.h"

namespace darko {

// Overrides for one ranged setting; unset fields use the global value.
struct SettingOverride {
    Opt<float> min;
    Opt<float> max;
    Opt<float> step;
    Opt<float> defaultValue;

    bool any() const { return min.has || max.has || step.has || defaultValue.has; }
};

// A track's overrides for volume (%), speed (x) and skip amount (s).
struct TrackSettings {
    SettingOverride volume;
    SettingOverride speed;
    SettingOverride skip;

    bool any() const { return volume.any() || speed.any() || skip.any(); }
};

// Overrides by track name, lower case.
using TrackSettingsMap = std::map<std::string, TrackSettings>;

/* Parses tracks.ini:
 *   [file name.wav]
 *   volume_default = 40
 *   volume_max = 80
 * Keys: volume_, speed_ or skip_ followed by min, max, step (or increment,
 *   interval) or default. Lines starting with # or ; are comments.
 * Bad lines are skipped and added to errors (detail "line N: ..."); returns
 * false if there were any. */
bool parseTrackSettings(const std::string& text, TrackSettingsMap& out, std::vector<Error>& errors);

// "volume max 80 default 40, skip step 15", or "none".
std::string describeOverrides(const TrackSettings& s);

} // namespace darko
