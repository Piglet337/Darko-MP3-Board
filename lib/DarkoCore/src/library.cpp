// library.cpp

// Builds playlist 0 and the .m3u playlists, and finds playlists by ID or name.

#include "library.h"

#include <algorithm>
#include <cctype>

namespace darko {
namespace {

std::string lower(std::string s) {
    for (char& c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));

    return s;
}

// "Party.m3u" -> "Party"
std::string playlistName(const std::string& file) {
    const std::string l = lower(file);

    return l.size() > 4 && l.compare(l.size() - 4, 4, ".m3u") == 0 ? file.substr(0, file.size() - 4) : file;
}

bool isNumber(const std::string& s) { return !s.empty() && s.find_first_not_of("0123456789") == std::string::npos; }

} // namespace

Library::Library() { playlists_.emplace_back(new Playlist()); }

void Library::load(const std::vector<std::string>& names, const std::map<std::string, std::string>& m3u) {
    Playlist& all = *playlists_[0];

    all.setTracks(names);
    all.setTrackSettings(settings_);

    std::vector<Track> tracks; // every track, alphabetical, with its global index

    for (size_t i = 0; i < all.size(); i++)
        tracks.push_back(all.track(i)); // play order may differ; sort below

    std::sort(tracks.begin(), tracks.end(), [](const Track& a, const Track& b) { return a.index < b.index; });

    std::vector<std::string> files;

    for (const auto& f : m3u)
        files.push_back(f.first);

    std::sort(files.begin(), files.end(),
              [](const std::string& a, const std::string& b) { return lower(a) < lower(b); });

    std::vector<std::unique_ptr<Playlist>> next;

    next.push_back(std::move(playlists_[0]));

    for (const auto& file : files) {
        const std::string name = playlistName(file);
        std::unique_ptr<Playlist> p;

        for (auto& old : playlists_) // reuse a playlist of the same name
            if (old && lower(old->name()) == lower(name))
                p = std::move(old);
        if (!p)
            p.reset(new Playlist());

        const std::vector<std::string> listed = parsePresetOrder(m3u.at(file));
        std::vector<Track> members;

        for (const auto& t : tracks)
            for (const auto& want : listed)
                if (lower(want) == lower(t.name)) {
                    members.push_back(t);
                    break;
                }

        p->setIdentity(static_cast<int>(next.size()), name);
        p->setTrackList(members);
        p->setPresetOrder(listed);
        p->setOrder(Playlist::Order::Preset);
        p->setTrackSettings(settings_);
        next.push_back(std::move(p));
    }

    playlists_ = std::move(next);
}

int Library::find(const std::string& idOrName) const {
    if (isNumber(idOrName)) {
        const size_t id = std::stoul(idOrName);
        return id < size() ? static_cast<int>(id) : -1;
    }

    const std::string want = lower(playlistName(idOrName));

    for (size_t i = 0; i < size(); i++)
        if (lower(playlists_[i]->name()) == want)
            return static_cast<int>(i);

    return -1;
}

void Library::setTrackSettings(const TrackSettingsMap& settings) {
    settings_ = settings;

    for (auto& p : playlists_)
        p->setTrackSettings(settings);
}

void Library::setTrackLength(const std::string& name, uint32_t lengthMs) {
    for (auto& p : playlists_)
        p->setTrackLength(name, lengthMs);
}

} // namespace darko
