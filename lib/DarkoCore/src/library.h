// library.h

// Every playlist on the card: playlist 0 holds every track, playlists 1.. come from the .m3u files.

#pragma once

#include <map>
#include <memory>
#include <string>
#include <vector>

#include "playlist.h"
#include "track_settings.h"

namespace darko {

/* Playlist 0 ("all") holds every .wav in the card root, alphabetically.
 * Each .m3u file in the root is another playlist (IDs 1.. in file-name
 * order, named after the file) holding the listed tracks that exist, in the
 * listed order. Playlists keep their address across load() as long as their
 * name stays, so a player pointing at one that disappeared must be moved
 * to another (e.g. playlist 0) after load(). */
class Library {
public:
    Library();

    // names: every file in the card root; m3u: playlist file name -> its text.
    void load(const std::vector<std::string>& names, const std::map<std::string, std::string>& m3u);

    size_t size() const { return playlists_.size(); }
    Playlist& at(size_t id) { return *playlists_[id]; }
    const Playlist& at(size_t id) const { return *playlists_[id]; }
    int find(const std::string& idOrName) const; // -1 if missing

    // Per-track overrides (tracks.ini) and lengths, for every playlist.
    void setTrackSettings(const TrackSettingsMap& settings);
    void setTrackLength(const std::string& name, uint32_t lengthMs);

private:
    std::vector<std::unique_ptr<Playlist>> playlists_;
    TrackSettingsMap settings_;
};

} // namespace darko
