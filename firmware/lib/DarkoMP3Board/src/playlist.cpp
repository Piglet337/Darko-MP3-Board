// playlist.cpp

// Track list filtering, ordering, selection and playlist.m3u parsing.

#include "playlist.h"

#include <cctype>
#include <map>

#include "audio_format.h"

namespace darko {
namespace {

std::string lower(std::string s) {
    for (char& c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));

    return s;
}

std::string bareName(const std::string& s) {
    size_t start = s.find_last_of('/');

    return start == std::string::npos ? s : s.substr(start + 1);
}

std::string trim(const std::string& s) {
    size_t b = s.find_first_not_of(" \t\r\n");

    if (b == std::string::npos)
        return "";

    size_t e = s.find_last_not_of(" \t\r\n");

    return s.substr(b, e - b + 1);
}

} // namespace

std::vector<std::string> parsePresetOrder(const std::string& text) {
    std::vector<std::string> out;
    size_t pos = 0;

    while (pos <= text.size()) {
        size_t nl = text.find('\n', pos);

        if (nl == std::string::npos)
            nl = text.size();

        std::string line = trim(text.substr(pos, nl - pos));

        if (!line.empty() && line[0] != '#')
            out.push_back(bareName(line));

        pos = nl + 1;
    }

    return out;
}

void Playlist::setIdentity(int id, const std::string& name) {
    id_ = id;
    name_ = name;
}

void Playlist::setTracks(const std::vector<std::string>& names) {
    std::vector<Track> list;

    for (const auto& n : names) {
        Track t;
        t.name = bareName(n);

        if (isAudioName(t.name))
            list.push_back(t);
    }

    std::sort(list.begin(), list.end(), [](const Track& a, const Track& b) {
        const std::string la = lower(a.name);
        const std::string lb = lower(b.name);

        return la != lb ? la < lb : a.name < b.name;
    });

    for (size_t i = 0; i < list.size(); i++)
        list[i].index = static_cast<int>(i);

    setTrackList(list);
}

void Playlist::setTrackList(const std::vector<Track>& tracks) {
    const std::string previous = hasCurrent() ? current() : "";

    std::map<std::string, uint32_t> lengths; // known lengths survive a rescan

    for (const auto& t : tracks_)
        lengths[lower(t.name)] = t.lengthMs;

    tracks_ = tracks;

    for (auto& t : tracks_) {
        auto len = lengths.find(lower(t.name));

        if (!t.lengthMs && len != lengths.end())
            t.lengthMs = len->second;
    }
    if (!settings_.empty())
        applySettings();

    current_ = -1;

    if (order_ == Order::Shuffled)
        order_ = Order::Alphabetical; // old shuffle no longer valid

    rebuildOrder();

    if (!previous.empty())
        selectByName(previous);
}

void Playlist::setTrackSettings(const TrackSettingsMap& settings) {
    settings_ = settings;

    applySettings();
}

void Playlist::applySettings() {
    for (auto& t : tracks_) {
        auto s = settings_.find(lower(t.name));
        t.settings = s == settings_.end() ? TrackSettings() : s->second;
    }
}

bool Playlist::setTrackLength(const std::string& name, uint32_t lengthMs) {
    const std::string want = lower(bareName(name));

    for (auto& t : tracks_) {
        if (lower(t.name) == want) {
            t.lengthMs = lengthMs;
            return true;
        }
    }

    return false;
}

const Track* Playlist::currentTrack() const { return hasCurrent() ? &track(static_cast<size_t>(current_)) : nullptr; }

void Playlist::setPresetOrder(const std::vector<std::string>& names) {
    preset_ = names;

    if (order_ == Order::Preset)
        setOrder(Order::Preset);
}

void Playlist::setOrder(Order order) {
    const int track = hasCurrent() ? order_idx_[current_] : -1;
    order_ = order;

    rebuildOrder();

    current_ = positionOfTrack(track);
}

void Playlist::shuffle(const RandomFn& random) {
    const int track = hasCurrent() ? order_idx_[current_] : -1;
    order_ = Order::Shuffled;

    order_idx_.clear();

    for (size_t i = 0; i < tracks_.size(); i++)
        order_idx_.push_back(static_cast<int>(i));
    for (size_t i = order_idx_.size(); i > 1; i--) { // Fisher-Yates

        size_t j = random(static_cast<uint32_t>(i));

        std::swap(order_idx_[i - 1], order_idx_[j]);
    }

    current_ = positionOfTrack(track);
}

void Playlist::rebuildOrder() {
    order_idx_.clear();

    std::vector<bool> used(tracks_.size(), false);

    if (order_ == Order::Preset) {
        for (const auto& want : preset_) {
            const std::string lw = lower(bareName(want));

            for (size_t i = 0; i < tracks_.size(); i++) {
                if (!used[i] && lower(tracks_[i].name) == lw) {
                    used[i] = true;

                    order_idx_.push_back(static_cast<int>(i));

                    break;
                }
            }
        }
    }
    for (size_t i = 0; i < tracks_.size(); i++)
        if (!used[i])
            order_idx_.push_back(static_cast<int>(i));
}

int Playlist::positionOfTrack(int trackIndex) const {
    for (size_t p = 0; p < order_idx_.size(); p++)
        if (order_idx_[p] == trackIndex)
            return static_cast<int>(p);

    return -1;
}

const std::string& Playlist::current() const {
    static const std::string none;

    return hasCurrent() ? at(static_cast<size_t>(current_)) : none;
}

bool Playlist::select(size_t position) {
    if (position >= size())
        return false;

    current_ = static_cast<int>(position);

    return true;
}

bool Playlist::selectByName(const std::string& name) {
    const std::string want = lower(bareName(name));

    for (size_t p = 0; p < size(); p++)
        if (lower(at(p)) == want)
            return select(p);

    return false;
}

bool Playlist::selectRandom(const RandomFn& random) {
    if (empty())
        return false;

    const uint32_t n = static_cast<uint32_t>(size());

    if (n == 1)
        return select(0);
    if (!hasCurrent())
        return select(random(n));

    uint32_t r = random(n - 1); // pick among the others

    if (static_cast<int>(r) >= current_)
        r++;

    return select(r);
}

bool Playlist::next(bool wrap) {
    if (empty())
        return false;
    if (!hasCurrent())
        return select(0);
    if (static_cast<size_t>(current_) + 1 < size())
        return select(current_ + 1);

    return wrap && select(0);
}

bool Playlist::previous(bool wrap) {
    if (empty())
        return false;
    if (!hasCurrent())
        return select(size() - 1);
    if (current_ > 0)
        return select(current_ - 1);

    return wrap && select(size() - 1);
}

} // namespace darko
