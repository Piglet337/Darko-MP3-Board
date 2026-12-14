// player_modes.h

// Player states and modes: play state, end-of-track (loop) modes, and the adjustable settings.

#pragma once

namespace darko {

enum class PlayState { Idle, Playing, Paused };

// What happens when a track plays to the end.
enum class CompletionMode {
    Stop,        // return to idle
    LoopForever, // replay until stopped
    LoopCount,   // play the track N times in total, then stop
    Next,        // play the next track in the playlist order
};

enum class Setting { Volume, Speed, Skip };
enum class Adjust { Set, Up, Down, Reset, SetMin, SetMax, SetStep, SetDefault };

} // namespace darko
