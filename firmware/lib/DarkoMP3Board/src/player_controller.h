// player_controller.h

/* Playback logic independent of the hardware: play state, navigation, volume, speed and skip settings,
 * and end-of-track modes. */

#pragma once

#include <cstdint>
#include <string>

#include "adjustable.h"
#include "audio_backend.h"
#include "player_info.h"
#include "player_modes.h"
#include "playlist.h"
#include "track.h"

namespace darko {

struct PlayerSettings {
    float volumeMin = 0;       // %
    float volumeMax = 100;     // %
    float volumeStep = 5;      // %
    float volumeDefault = 25;  // %
    float speedMin = 0.5f;     // x (playback rate)
    float speedMax = 2.0f;     // x
    float speedStep = 0.1f;    // x
    float speedDefault = 1.0f; // x
    float skipMin = 1;         // s
    float skipMax = 300;       // s
    float skipStep = 5;        // s
    float skipDefault = 10;    // s
};

/* All playback logic, independent of the audio hardware.
 *
 * Navigation (next/previous/select/random) keeps the "playing-ness": while
 * Playing or Paused the new track starts playing; while Idle only the
 * selection moves. */
class PlayerController {
public:
    PlayerController(AudioBackend& backend, Playlist& playlist, RandomFn random,
                     const PlayerSettings& settings = PlayerSettings());

    // Playback
    bool start(); // Idle: play selected (or first) track. Paused: resume.
    bool restart();
    bool pause();
    bool resume();
    bool togglePause();
    void stop();

    // Inter-track navigation (manual next/previous always wrap)
    bool next();
    bool previous();
    bool select(size_t position);
    bool selectByName(const std::string& name);
    bool selectRandom();

    // Intra-track navigation
    bool skipForward();
    bool skipBackward();

    // Volume, speed and skip amount
    bool adjust(Setting which, Adjust op, float value = 0);
    const Adjustable& setting(Setting which) const;

    // Speaker output (applies immediately, also mid-track)
    void setLayout(Layout layout);
    Layout layout() const { return layout_; }

    // Completion behaviour
    void setCompletion(CompletionMode mode, uint32_t loopCount = 0);
    void setWrapPlaylist(bool wrap) { wrap_ = wrap; }
    void setResetVolumeOnComplete(bool on) { resetVolumeOnComplete_ = on; }
    CompletionMode completionMode() const { return mode_; }
    uint32_t loopCount() const { return loopCount_; }
    bool wrapPlaylist() const { return wrap_; }
    bool resetVolumeOnComplete() const { return resetVolumeOnComplete_; }

    /* Switches to another playlist (e.g. from a Library). Playing or paused:
	 * the new playlist starts from its first track. Idle: it is only selected. */
    bool setPlaylist(Playlist& playlist);

    // Call continuously from the main loop.
    void update();

    PlayState state() const { return state_; }
    uint32_t positionMs() const { return backend_.positionMs(); }
    uint32_t durationMs() const { return backend_.durationMs(); }
    const Playlist& playlist() const { return *playlist_; }
    Playlist& playlist() { return *playlist_; }
    uint32_t playNumber() const { return playNumber_; }   // 1-based, for LoopCount
    const Error& lastError() const { return lastError_; } // last track that failed to open
    uint32_t failureCount() const { return failures_; }   // failed opens so far

    PlayerInfo info() const; // snapshot of everything above

private:
    // direction: +1/-1 = on failure try the following/preceding tracks; 0 = don't skip
    bool openCurrent(bool replay = false, int direction = 0);
    bool afterNavigation(bool moved, bool wasActive, int direction);
    void onTrackFinished();
    Adjustable& mutableSetting(Setting which);
    void applySetting(Setting which);
    void applyTrack(); // the current track's overrides

    /* A setting as the listener left it (base: global ranges) and as it is now
	 * (active: base plus the current track's overrides). */
    struct Slot {
        explicit Slot(const Adjustable& a) : base(a), active(a) {}
        Adjustable base;
        Adjustable active;
        SettingOverride override;
    };
    Slot& slot(Setting which);
    static void applyOverride(Slot& s, const SettingOverride& o);

    AudioBackend& backend_;
    Playlist* playlist_;
    RandomFn random_;
    Slot volume_;
    Slot speed_;
    Slot skip_;

    PlayState state_ = PlayState::Idle;
    CompletionMode mode_ = CompletionMode::Stop;
    Layout layout_ = Layout::Stereo;
    uint32_t loopCount_ = 0;  // plays
    uint32_t playNumber_ = 0; // plays
    uint32_t failures_ = 0;   // failed opens
    bool wrap_ = true;
    bool resetVolumeOnComplete_ = false;
    Error lastError_;
};

} // namespace darko
