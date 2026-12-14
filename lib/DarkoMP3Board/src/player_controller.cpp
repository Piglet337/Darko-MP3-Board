// player_controller.cpp

// Player controller: playback, track navigation, skipping, settings and completion modes.

#include "player_controller.h"

#include <utility>

namespace darko {

PlayerController::PlayerController(AudioBackend& backend, Playlist& playlist, RandomFn random, const PlayerSettings& s)
    : backend_(backend), playlist_(&playlist), random_(std::move(random)),
      volume_(Adjustable(s.volumeMin, s.volumeMax, s.volumeStep, s.volumeDefault)),
      speed_(Adjustable(s.speedMin, s.speedMax, s.speedStep, s.speedDefault)),
      skip_(Adjustable(s.skipMin, s.skipMax, s.skipStep, s.skipDefault)) {}

void PlayerController::setLayout(Layout layout) {
    layout_ = layout;

    backend_.setLayout(layout);
}

// ---- Playback -------------------------------------------------------------

bool PlayerController::openCurrent(bool replay, int direction) {
    if (!playlist_->hasCurrent() && !playlist_->next(true))
        return false;

    if (state_ != PlayState::Idle)
        backend_.close();

    const size_t attempts = direction ? playlist_->size() : 1;
    bool opened = false;

    for (size_t a = 0; a < attempts && !opened; a++) {
        if (a > 0) {
            if (direction > 0)
                playlist_->next(true);
            else
                playlist_->previous(true);
        }

        opened = backend_.open(playlist_->current());

        if (!opened) {
            failures_++;

            lastError_ = backend_.lastError().withDetail(playlist_->current());
        }
    }

    if (!opened) {
        state_ = PlayState::Idle;
        return false;
    }

    if (backend_.durationMs())
        playlist_->setTrackLength(playlist_->current(), backend_.durationMs());
    if (!replay)
        applyTrack();

    backend_.setVolume(volume_.active.value());
    backend_.setSpeed(speed_.active.value());

    state_ = PlayState::Playing;
    playNumber_ = replay ? playNumber_ + 1 : 1;

    return true;
}

bool PlayerController::start() {
    switch (state_) {
    case PlayState::Playing:
        return true;
    case PlayState::Paused:
        return resume();
    case PlayState::Idle:
        break;
    }

    return openCurrent(false, +1);
}

bool PlayerController::restart() { return openCurrent(); }

bool PlayerController::pause() {
    if (state_ != PlayState::Playing)
        return false;

    backend_.setPaused(true);

    state_ = PlayState::Paused;

    return true;
}

bool PlayerController::resume() {
    if (state_ != PlayState::Paused)
        return false;

    backend_.setPaused(false);

    state_ = PlayState::Playing;

    return true;
}

bool PlayerController::togglePause() {
    switch (state_) {
    case PlayState::Playing:
        return pause();
    case PlayState::Paused:
        return resume();
    case PlayState::Idle:
        break;
    }

    return start();
}

void PlayerController::stop() {
    if (state_ != PlayState::Idle)
        backend_.close();

    state_ = PlayState::Idle;
}

// ---- Inter-track navigation ----------------------------------------------

bool PlayerController::afterNavigation(bool moved, bool wasActive, int direction) {
    if (!moved)
        return false;

    return wasActive ? openCurrent(false, direction) : true;
}

bool PlayerController::next() {
    const bool active = state_ != PlayState::Idle;

    return afterNavigation(playlist_->next(true), active, +1);
}

bool PlayerController::previous() {
    const bool active = state_ != PlayState::Idle;

    return afterNavigation(playlist_->previous(true), active, -1);
}

bool PlayerController::select(size_t position) {
    const bool active = state_ != PlayState::Idle;

    return afterNavigation(playlist_->select(position), active, 0);
}

bool PlayerController::selectByName(const std::string& name) {
    const bool active = state_ != PlayState::Idle;

    return afterNavigation(playlist_->selectByName(name), active, 0);
}

bool PlayerController::selectRandom() {
    const bool active = state_ != PlayState::Idle;

    return afterNavigation(playlist_->selectRandom(random_), active, +1);
}

// ---- Intra-track navigation ----------------------------------------------

bool PlayerController::skipForward() {
    if (state_ == PlayState::Idle)
        return false;

    const uint32_t target = backend_.positionMs() + static_cast<uint32_t>(skip_.active.value() * 1000);
    const uint32_t duration = backend_.durationMs();

    if (duration && target >= duration) {
        onTrackFinished();
        return true;
    }

    return backend_.seekMs(target);
}

bool PlayerController::skipBackward() {
    if (state_ == PlayState::Idle)
        return false;

    const uint32_t pos = backend_.positionMs();
    const uint32_t amount = static_cast<uint32_t>(skip_.active.value() * 1000);

    return backend_.seekMs(pos > amount ? pos - amount : 0);
}

// ---- Adjustments ----------------------------------------------------------

PlayerController::Slot& PlayerController::slot(Setting which) {
    switch (which) {
    case Setting::Volume:
        return volume_;
    case Setting::Speed:
        return speed_;
    case Setting::Skip:
        break;
    }

    return skip_;
}

Adjustable& PlayerController::mutableSetting(Setting which) { return slot(which).active; }

const Adjustable& PlayerController::setting(Setting which) const {
    return const_cast<PlayerController*>(this)->mutableSetting(which);
}

void PlayerController::applySetting(Setting which) {
    if (which == Setting::Volume)
        backend_.setVolume(volume_.active.value());
    if (which == Setting::Speed)
        backend_.setSpeed(speed_.active.value());
}

void PlayerController::applyOverride(Slot& s, const SettingOverride& o) {
    const Adjustable& b = s.base;
    Adjustable a(o.min.has ? o.min.value : b.min(), o.max.has ? o.max.value : b.max(),
                 o.step.has ? o.step.value : b.step(), o.defaultValue.has ? o.defaultValue.value : b.defaultValue());

    if (!o.defaultValue.has)
        a.set(b.value()); // the listener's level carries over

    s.active = a;
    s.override = o;
}

void PlayerController::applyTrack() {
    const Track* t = playlist_->currentTrack();
    const TrackSettings none;
    const TrackSettings& o = t ? t->settings : none;

    applyOverride(volume_, o.volume);
    applyOverride(speed_, o.speed);
    applyOverride(skip_, o.skip);
}

/* Value changes follow the listener (base) unless the track sets its own
 * default. Range changes are global unless the track overrides that field,
 * in which case they last until the track changes. */
bool PlayerController::adjust(Setting which, Adjust op, float value) {
    Slot& s = slot(which);
    Adjustable& a = s.active;
    Adjustable& b = s.base;
    const SettingOverride& o = s.override;
    bool ok = true;

    switch (op) {
    case Adjust::Set: {
        a.set(value);
        break;
    }
    case Adjust::Up: {
        a.up();
        break;
    }
    case Adjust::Down: {
        a.down();
        break;
    }
    case Adjust::Reset: {
        a.reset();
        break;
    }
    case Adjust::SetMin: {
        ok = a.setMin(value);

        if (ok && !o.min.has)
            b.setMin(value);

        break;
    }
    case Adjust::SetMax: {
        ok = a.setMax(value);

        if (ok && !o.max.has)
            b.setMax(value);

        break;
    }
    case Adjust::SetStep: {
        ok = a.setStep(value);

        if (ok && !o.step.has)
            b.setStep(value);

        break;
    }
    case Adjust::SetDefault: {
        ok = a.setDefault(value);

        if (ok && !o.defaultValue.has)
            b.setDefault(value);

        break;
    }
    }
    if (ok && !o.defaultValue.has)
        b.set(a.value());
    if (ok)
        applySetting(which);

    return ok;
}

// ---- Playlists and info ------------------------------------------------------

bool PlayerController::setPlaylist(Playlist& playlist) {
    const bool active = state_ != PlayState::Idle;

    if (active)
        stop();

    playlist_ = &playlist;

    if (!playlist_->hasCurrent() && !playlist_->next(true))
        return !active;

    if (active)
        playlist_->select(0);

    return active ? openCurrent(false, +1) : true;
}

PlayerInfo PlayerController::info() const {
    PlayerInfo i;
    const Track* t = playlist_->currentTrack();
    i.hasTrack = t != nullptr;
    i.track = t ? *t : Track();
    i.trackPosition = playlist_->currentIndex();
    i.playlistId = playlist_->id();
    i.playlistName = playlist_->name();
    i.state = state_;
    i.positionMs = state_ == PlayState::Idle ? 0 : backend_.positionMs();
    i.durationMs = state_ == PlayState::Idle ? 0 : backend_.durationMs();
    i.volume = volume_.active.value();
    i.speed = speed_.active.value();
    i.skip = skip_.active.value();
    i.loopType = mode_;
    i.loopCount = loopCount_;
    i.playNumber = playNumber_;
    i.wrap = wrap_;
    i.resetVolumeOnComplete = resetVolumeOnComplete_;
    i.output = layout_;

    return i;
}

// ---- Completion -----------------------------------------------------------

void PlayerController::setCompletion(CompletionMode mode, uint32_t loopCount) {
    mode_ = mode;
    loopCount_ = loopCount;
}

void PlayerController::update() {
    if (state_ == PlayState::Playing && !backend_.update())
        onTrackFinished();
}

void PlayerController::onTrackFinished() {
    if (resetVolumeOnComplete_) {
        adjust(Setting::Volume, Adjust::Reset);
    }

    switch (mode_) {
    case CompletionMode::Stop: {
        stop();
        return;
    }
    case CompletionMode::LoopForever: {
        openCurrent(true);
        return;
    }
    case CompletionMode::LoopCount:
        if (playNumber_ < (loopCount_ ? loopCount_ : 1)) {
            openCurrent(true);
        } else {
            stop();
        }
        return;
    case CompletionMode::Next:
        if (playlist_->next(wrap_)) {
            openCurrent(false, +1);
        } else {
            stop();
            playlist_->select(0); // ready to play the list again
        }
        return;
    }
}

} // namespace darko
