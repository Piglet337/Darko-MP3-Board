// buttons.cpp

/* Action names and groups, running an action on the player, parsing button selectors and mapping
 * events to actions. */

#include "buttons.h"

#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <set>

namespace darko {
namespace {

struct ActionInfo {
    Action action;
    const char* name;
    uint32_t groups;
};

const ActionInfo kActions[] = {
    {Action::None, "none", 0},
    {Action::Play, "play", Group::Playback},
    {Action::Restart, "restart", Group::Playback},
    {Action::Pause, "pause", Group::Playback},
    {Action::Resume, "resume", Group::Playback},
    {Action::TogglePause, "toggle", Group::Playback},
    {Action::Stop, "stop", Group::Playback},
    {Action::Next, "next", Group::Intertrack},
    {Action::Previous, "prev", Group::Intertrack},
    {Action::Random, "random", Group::Intertrack},
    {Action::SkipForward, "fwd", Group::Intratrack},
    {Action::SkipBackward, "back", Group::Intratrack},
    {Action::SkipUp, "skip_up", Group::Intratrack},
    {Action::SkipDown, "skip_down", Group::Intratrack},
    {Action::SkipReset, "skip_reset", Group::Intratrack},
    {Action::VolumeUp, "vol_up", Group::Volume},
    {Action::VolumeDown, "vol_down", Group::Volume},
    {Action::VolumeReset, "vol_reset", Group::Volume},
    {Action::SpeedUp, "speed_up", Group::Speed},
    {Action::SpeedDown, "speed_down", Group::Speed},
    {Action::SpeedReset, "speed_reset", Group::Speed},
};

struct GroupName {
    const char* name;
    uint32_t mask;
};

const GroupName kGroups[] = {
    {"playback", Group::Playback},
    {"navigation", Group::Navigation},
    {"nav", Group::Navigation},
    {"intertrack", Group::Intertrack},
    {"inter-track", Group::Intertrack},
    {"intratrack", Group::Intratrack},
    {"intra-track", Group::Intratrack},
    {"adjustment", Group::Adjustment},
    {"adjustments", Group::Adjustment},
    {"volume", Group::Volume},
    {"speed", Group::Speed},
};

std::string lower(std::string s) {
    for (char& c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));

    return s;
}

std::string trim(const std::string& s) {
    size_t b = s.find_first_not_of(" \t");

    if (b == std::string::npos)
        return "";

    return s.substr(b, s.find_last_not_of(" \t") - b + 1);
}

bool digitsOnly(const std::string& s) { return !s.empty() && s.find_first_not_of("0123456789") == std::string::npos; }

// "<prefix>N" or "<prefix>A-B" -> range. False if the token isn't of that form.
bool parseNumbered(const std::string& tok, const char* longPrefix, char shortPrefix, int& lo, int& hi) {
    std::string rest;
    const std::string lp(longPrefix);

    if (tok.compare(0, lp.size(), lp) == 0)
        rest = tok.substr(lp.size());
    else if (tok.size() > 1 && tok[0] == shortPrefix && std::isdigit(static_cast<unsigned char>(tok[1])))
        rest = tok.substr(1);
    else
        return false;

    const size_t dash = rest.find('-');
    const std::string a = rest.substr(0, dash);
    const std::string b = dash == std::string::npos ? a : rest.substr(dash + 1);

    if (!digitsOnly(a) || !digitsOnly(b))
        return false;

    lo = std::atoi(a.c_str());
    hi = std::atoi(b.c_str());

    return true;
}

} // namespace

const char* actionName(Action a) {
    for (const auto& i : kActions)
        if (i.action == a)
            return i.name;

    return "none";
}

bool parseAction(const std::string& name, Action& out) {
    std::string n = lower(name);

    if (n == "previous")
        n = "prev";
    if (n == "forward" || n == "ff")
        n = "fwd";
    if (n == "rewind" || n == "rew")
        n = "back";
    if (n == "start")
        n = "play";
    for (const auto& i : kActions)
        if (n == i.name)
            return out = i.action, true;

    return false;
}

uint32_t actionGroups(Action a) {
    for (const auto& i : kActions)
        if (i.action == a)
            return i.groups;

    return 0;
}

bool performAction(Action a, PlayerController& p) {
    switch (a) {
    case Action::None:
        return false;
    case Action::Play:
        return p.start();
    case Action::Restart:
        return p.restart();
    case Action::Pause:
        return p.pause();
    case Action::Resume:
        return p.resume();
    case Action::TogglePause:
        return p.togglePause();
    case Action::Stop: {
        p.stop();
        return true;
    }
    case Action::Next:
        return p.next();
    case Action::Previous:
        return p.previous();
    case Action::Random:
        return p.selectRandom();
    case Action::SkipForward:
        return p.skipForward();
    case Action::SkipBackward:
        return p.skipBackward();
    case Action::SkipUp:
        return p.adjust(Setting::Skip, Adjust::Up);
    case Action::SkipDown:
        return p.adjust(Setting::Skip, Adjust::Down);
    case Action::SkipReset:
        return p.adjust(Setting::Skip, Adjust::Reset);
    case Action::VolumeUp:
        return p.adjust(Setting::Volume, Adjust::Up);
    case Action::VolumeDown:
        return p.adjust(Setting::Volume, Adjust::Down);
    case Action::VolumeReset:
        return p.adjust(Setting::Volume, Adjust::Reset);
    case Action::SpeedUp:
        return p.adjust(Setting::Speed, Adjust::Up);
    case Action::SpeedDown:
        return p.adjust(Setting::Speed, Adjust::Down);
    case Action::SpeedReset:
        return p.adjust(Setting::Speed, Adjust::Reset);
    }

    return false;
}

std::string buttonLabel(const ButtonDef& b) { return b.label.empty() ? actionName(b.press) : b.label; }

std::vector<size_t> selectButtons(const std::vector<ButtonDef>& defs, const std::string& selector, std::string& err) {
    std::set<size_t> chosen;

    err.clear();

    size_t start = 0;
    bool any = false;

    while (start <= selector.size()) {
        size_t comma = selector.find(',', start);

        if (comma == std::string::npos)
            comma = selector.size();

        const std::string tok = lower(trim(selector.substr(start, comma - start)));
        start = comma + 1;

        if (tok.empty())
            continue;

        any = true;

        std::vector<size_t> hits;
        int lo;
        int hi;

        if (tok == "all") {
            for (size_t i = 0; i < defs.size(); i++)
                hits.push_back(i);
        } else if (parseNumbered(tok, "port", 'p', lo, hi)) {
            if (lo > hi) {
                err = "bad port range " + tok;

                return {};
            }
            for (size_t i = 0; i < defs.size(); i++)
                if (defs[i].port >= lo && defs[i].port <= hi)
                    hits.push_back(i);
        } else if (parseNumbered(tok, "gpio", 'g', lo, hi)) {
            if (lo > hi) {
                err = "bad gpio range " + tok;

                return {};
            }
            for (size_t i = 0; i < defs.size(); i++) {
                const ButtonDef& d = defs[i];

                if ((d.switchGpio >= lo && d.switchGpio <= hi) || (d.ledGpio >= lo && d.ledGpio <= hi))
                    hits.push_back(i);
            }
        } else {
            uint32_t mask = 0;

            for (const auto& g : kGroups)
                if (tok == g.name)
                    mask = g.mask;
            for (size_t i = 0; i < defs.size(); i++) {
                if (mask ? (actionGroups(defs[i].press) & mask) != 0 : lower(buttonLabel(defs[i])) == tok)
                    hits.push_back(i);
            }
        }
        if (hits.empty()) {
            err = "no button matches '" + tok + "'";

            return {};
        }

        chosen.insert(hits.begin(), hits.end());
    }
    if (!any) {
        err = "no buttons selected";

        return {};
    }

    return std::vector<size_t>(chosen.begin(), chosen.end());
}

} // namespace darko

namespace darko {

Action actionForEvent(const ButtonDef& b, const ButtonEvent& e) {
    if (e.type == ButtonEventType::Hold)
        return b.hold != Action::None ? b.hold : b.press;
    if (e.type == ButtonEventType::Release && !e.wasHeld)
        return b.press;

    return Action::None;
}

} // namespace darko
