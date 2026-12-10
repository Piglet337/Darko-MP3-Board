// playlist.h

/* The track list: WAV files in the card root, in alphabetical, preset (playlist.m3u) or shuffled
 * order. */

#pragma once

#include <algorithm>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>

#include "track.h"

namespace darko {

// Returns a uniformly random integer in [0, bound).
using RandomFn = std::function<uint32_t(uint32_t bound)>;

/* The .wav files in the SD card root, in a chosen play order.
 * Indices (at, select, currentIndex) refer to positions in the play order. */
class Playlist {
public:
    // Playback method: alphabetical, the playlist file's order (Preset), or shuffled.
    enum class Order { Alphabetical, Preset, Shuffled };

    // Playlist 0 is every track; playlists 1.. come from .m3u files (see Library).
    void setIdentity(int id, const std::string& name);
    int id() const { return id_; }
    const std::string& name() const { return name_; }

    /* Keeps visible *.wav / *.wave names (case-insensitive), sorted alphabetically.
	 * The current track stays selected if it is still in the list. */
    void setTracks(const std::vector<std::string>& names);
    // Same, from Track objects that keep their index, length and settings.
    void setTrackList(const std::vector<Track>& tracks);
    // Order used by Order::Preset; unlisted tracks follow alphabetically.
    void setPresetOrder(const std::vector<std::string>& names);
    void setOrder(Order order);
    void shuffle(const RandomFn& random); // switches to Order::Shuffled
    Order order() const { return order_; }

    size_t size() const { return order_idx_.size(); }
    bool empty() const { return order_idx_.empty(); }
    const std::string& at(size_t position) const { return track(position).name; }
    const Track& track(size_t position) const { return tracks_[order_idx_[position]]; }

    bool hasCurrent() const { return current_ >= 0; }
    int currentIndex() const { return current_; }
    const std::string& current() const;
    const Track* currentTrack() const; // nullptr if nothing is selected

    // Length of the named track (case-insensitive); false if there is no such track.
    bool setTrackLength(const std::string& name, uint32_t lengthMs);
    // Per-track overrides (from tracks.ini); kept for tracks added by later setTracks calls.
    void setTrackSettings(const TrackSettingsMap& settings);

    bool select(size_t position);
    bool selectByName(const std::string& name);
    bool selectRandom(const RandomFn& random);
    bool next(bool wrap);     // no selection -> first track
    bool previous(bool wrap); // no selection -> last track

private:
    void rebuildOrder();
    void applySettings();
    int positionOfTrack(int trackIndex) const;

    std::vector<Track> tracks_; // alphabetical
    TrackSettingsMap settings_;
    std::string name_ = "all";
    int id_ = 0;
    std::vector<std::string> preset_;
    std::vector<int> order_idx_; // play order -> index into tracks_
    Order order_ = Order::Alphabetical;
    int current_ = -1; // position in order_idx_
};

// One file name per line; blank lines and lines starting with '#' are ignored.
std::vector<std::string> parsePresetOrder(const std::string& text);

} // namespace darko
