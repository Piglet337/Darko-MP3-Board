// player_info.h

// A snapshot of what the player is doing: track, playlist, position, settings and loop mode.

#pragma once

#include <cstdint>
#include <string>

#include "player_modes.h"
#include "speaker_layout.h"
#include "track.h"

namespace darko {

struct PlayerInfo {
    Track track;              // current track (valid if hasTrack)
    std::string playlistName; // current playlist
    PlayState state = PlayState::Idle;
    CompletionMode loopType = CompletionMode::Stop;
    Layout output = Layout::Stereo;
    float volume = 0;        // %
    float speed = 1;         // x (playback rate)
    float skip = 0;          // s
    uint32_t positionMs = 0; // ms
    uint32_t durationMs = 0; // ms; 0 = not known
    uint32_t loopCount = 0;  // plays, for LoopCount
    uint32_t playNumber = 0; // plays of this track so far
    int playlistId = 0;      // 0 = every track
    int trackPosition = -1;  // position in the playlist's play order, 0-based
    bool hasTrack = false;
    bool wrap = true;
    bool resetVolumeOnComplete = false;
};

} // namespace darko
