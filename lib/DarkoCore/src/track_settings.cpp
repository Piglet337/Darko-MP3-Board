// track_settings.cpp

// tracks.ini parsing and override descriptions.

#include "track_settings.h"

#include <cctype>
#include <cstdlib>
#include <sstream>

namespace darko {
namespace {

std::string lower(std::string s) {
    for (char& c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));

    return s;
}

std::string trim(const std::string& s) {
    size_t b = s.find_first_not_of(" \t\r\n");

    if (b == std::string::npos)
        return "";

    size_t e = s.find_last_not_of(" \t\r\n");

    return s.substr(b, e - b + 1);
}

bool parseNumber(const std::string& s, float& out) {
    if (s.empty())
        return false;

    char* end = nullptr;
    out = std::strtof(s.c_str(), &end);

    return end && *end == '\0';
}

// "volume_max" -> the field it sets, or nullptr.
Opt<float>* field(TrackSettings& s, const std::string& key) {
    const size_t us = key.find('_');

    if (us == std::string::npos)
        return nullptr;

    const std::string setting = key.substr(0, us);
    const std::string part = key.substr(us + 1);

    SettingOverride* o = nullptr;

    if (setting == "volume")
        o = &s.volume;
    if (setting == "speed")
        o = &s.speed;
    if (setting == "skip")
        o = &s.skip;

    if (!o)
        return nullptr;

    if (part == "min")
        return &o->min;
    if (part == "max")
        return &o->max;
    if (part == "step" || part == "increment" || part == "interval")
        return &o->step;
    if (part == "default")
        return &o->defaultValue;

    return nullptr;
}

std::string num(float v) {
    std::ostringstream os;

    os << v;

    return os.str();
}

void describe(const char* name, const SettingOverride& o, std::string& out) {
    if (!o.any())
        return;

    if (!out.empty())
        out += ", ";

    out += name;

    if (o.min.has)
        out += " min " + num(o.min.value);
    if (o.max.has)
        out += " max " + num(o.max.value);
    if (o.step.has)
        out += " step " + num(o.step.value);
    if (o.defaultValue.has)
        out += " default " + num(o.defaultValue.value);
}

} // namespace

bool parseTrackSettings(const std::string& text, TrackSettingsMap& out, std::vector<Error>& errors) {
    errors.clear();

    TrackSettings* current = nullptr;
    size_t pos = 0;
    int lineNo = 0;
    auto fail = [&](ErrorCode code, const std::string& what) {
        errors.push_back(Error(code, "line " + std::to_string(lineNo) + (what.empty() ? "" : ": " + what)));
    };

    while (pos <= text.size()) {
        size_t nl = text.find('\n', pos);

        if (nl == std::string::npos)
            nl = text.size();

        const std::string line = trim(text.substr(pos, nl - pos));
        pos = nl + 1;

        lineNo++;

        if (line.empty() || line[0] == '#' || line[0] == ';')
            continue;

        if (line[0] == '[') {
            const size_t close = line.find(']');
            const std::string name = trim(line.substr(1, close == std::string::npos ? std::string::npos : close - 1));

            if (close == std::string::npos || name.empty()) {
                fail(ErrorCode::SettingsSyntax, line);

                current = nullptr;

                continue;
            }

            current = &out[lower(name)];

            continue;
        }

        const size_t eq = line.find('=');

        if (eq == std::string::npos) {
            fail(ErrorCode::SettingsSyntax, line);
            continue;
        }
        if (!current) {
            fail(ErrorCode::SettingBeforeTrack, line);
            continue;
        }

        const std::string key = lower(trim(line.substr(0, eq)));
        Opt<float>* f = field(*current, key);
        float v = 0;

        if (!f) {
            fail(ErrorCode::UnknownSetting, key);
            continue;
        }
        if (!parseNumber(trim(line.substr(eq + 1)), v)) {
            fail(ErrorCode::SettingNotNumber, key);
            continue;
        }

        *f = v;
    }

    return errors.empty();
}

std::string describeOverrides(const TrackSettings& s) {
    std::string out;

    describe("volume", s.volume, out);
    describe("speed", s.speed, out);
    describe("skip", s.skip, out);

    return out.empty() ? "none" : out;
}

} // namespace darko
