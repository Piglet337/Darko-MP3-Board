// commands.cpp

// Serial console command parsing and replies ("ok: ..." or "error: ...").

#include "commands.h"

#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <sstream>
#include <vector>

namespace darko {
namespace {

const char* kHelp = "ok: commands\n"
                    "  play | restart | pause | resume | toggle | stop\n"
                    "  next | prev | select <number|name> | random | list\n"
                    "  order alpha|preset|shuffle\n"
                    "  track [number|name]                track details: length, index, overrides\n"
                    "  playlists | playlist <id|name>     list / switch (0 = every track, 1.. = .m3u files)\n"
                    "  fwd | back                         skip within the track\n"
                    "  vol | speed | skip [up|down|reset|set <v>|min <v>|max <v>|step <v>|default <v>|<v>]\n"
                    "  mode stop | loop | loop <times> | next\n"
                    "  wrap on|off                        playlist wraps in 'next' mode\n"
                    "  volreset on|off                    reset volume when a track ends\n"
                    "  output mono|stereo                 speaker output (one amp, or left + right amps)\n"
                    "  status | errors [clear] | help     errors: recent errors with codes (E101 ...)\n"
                    "  version | ping                     firmware version / is the board there";

const char* kHelpButtons =
    "\nButtons and LEDs (<buttons> = all | p3 | p1-4 | gpio7 | play | playback | navigation |\n"
    "  intertrack | intratrack | adjustment | volume | speed, comma-separated, no spaces):\n"
    "  buttons                            list ports, pins and functions\n"
    "  led <buttons> on | off | status\n"
    "  led <buttons> toggle [onoff|maxoff|maxmin]\n"
    "  led <buttons> bright [up|down|reset|set <%>|min <%>|max <%>|step <%>|default <%>|<%>]\n"
    "  led <buttons> pattern <name|id>\n"
    "  led <buttons> sync on|off          on: patterns follow one global clock; off: restart when set\n"
    "  patterns | pattern <name|id>       list / show\n"
    "  pattern <name|id> [rise <ms>] [high <ms>] [fall <ms>] [low <ms>] [shape <s>]\n"
    "      [rise-shape <s>] [fall-shape <s>] [ramps in|out] [period <ms> | freq <hz>] [type wave|flicker]\n"
    "      shapes: linear, ease-in, ease-out, ease-in-out, bounce. A new name creates a pattern.";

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

std::vector<std::string> words(const std::string& s) {
    std::istringstream in(s);
    std::vector<std::string> out;

    for (std::string w; in >> w;)
        out.push_back(lower(w));

    return out;
}

bool parseFloat(const std::string& s, float& out) {
    if (s.empty())
        return false;

    char* end = nullptr;
    out = std::strtof(s.c_str(), &end);

    return end && *end == '\0';
}

bool parseCount(const std::string& s, uint32_t& out) {
    if (s.empty() || s.find_first_not_of("0123456789") != std::string::npos)
        return false;

    out = static_cast<uint32_t>(std::strtoul(s.c_str(), nullptr, 10));

    return true;
}

std::string num(float v) {
    char buf[24];

    std::snprintf(buf, sizeof buf, "%.2f", v);

    std::string s(buf);

    while (!s.empty() && s.back() == '0')
        s.pop_back();
    if (!s.empty() && s.back() == '.')
        s.pop_back();

    return s;
}

std::string clock(uint32_t ms) {
    char buf[16];

    std::snprintf(buf, sizeof buf, "%u:%02u", static_cast<unsigned>(ms / 60000), static_cast<unsigned>(ms / 1000 % 60));

    return buf;
}

const char* stateName(PlayState s) {
    switch (s) {
    case PlayState::Playing:
        return "playing";
    case PlayState::Paused:
        return "paused";
    case PlayState::Idle:
        break;
    }

    return "idle";
}

const char* orderName(Playlist::Order o) {
    switch (o) {
    case Playlist::Order::Preset:
        return "preset";
    case Playlist::Order::Shuffled:
        return "shuffle";
    case Playlist::Order::Alphabetical:
        break;
    }

    return "alpha";
}

std::string modeName(const PlayerController& p) {
    switch (p.completionMode()) {
    case CompletionMode::LoopForever:
        return "loop";
    case CompletionMode::LoopCount:
        return "loop " + std::to_string(p.loopCount());
    case CompletionMode::Next:
        return "next";
    case CompletionMode::Stop:
        break;
    }

    return "stop";
}

std::string describe(const char* name, const Adjustable& a, const char* unit = "") {
    return std::string("ok: ") + name + " " + num(a.value()) + unit + " (min " + num(a.min()) + ", max " +
           num(a.max()) + ", step " + num(a.step()) + ", default " + num(a.defaultValue()) + ")";
}

std::string error(const std::string& what) { return "error: " + what; }

/* Parses the options of a ranged setting, starting at args[from]:
 *   (nothing) | up | down | reset | <v> | set|min|max|step|interval|default <v>
 * Returns 0 = no change requested, 1 = op/v filled in, -1 = error (err set). */
int parseAdjust(const std::vector<std::string>& args, size_t from, Adjust& op, float& v, std::string& err) {
    if (args.size() <= from)
        return 0;

    const std::string& k = args[from];
    const size_t n = args.size() - from;

    if (n == 1) {
        if (k == "up")
            return op = Adjust::Up, 1;
        if (k == "down")
            return op = Adjust::Down, 1;
        if (k == "reset")
            return op = Adjust::Reset, 1;
        if (parseFloat(k, v))
            return op = Adjust::Set, 1;
    }
    if (k == "set")
        op = Adjust::Set;
    else if (k == "min")
        op = Adjust::SetMin;
    else if (k == "max")
        op = Adjust::SetMax;
    else if (k == "step" || k == "interval")
        op = Adjust::SetStep;
    else if (k == "default")
        op = Adjust::SetDefault;
    else
        return err = "unknown option '" + k + "'", -1;

    if (n != 2 || !parseFloat(args[from + 1], v))
        return err = k + " needs a number", -1;

    return 1;
}

} // namespace

CommandProcessor::CommandProcessor(PlayerController& player, RandomFn random, ButtonPanel* panel, Library* library)
    : player_(player), random_(std::move(random)), panel_(panel), library_(library) {}

std::string CommandProcessor::execute(const std::string& rawLine) {
    const std::string line = trim(rawLine);

    if (line.empty())
        return "";

    const size_t sp = line.find_first_of(" \t");
    const std::string verb = lower(line.substr(0, sp));
    const std::string rest = sp == std::string::npos ? "" : trim(line.substr(sp));
    const std::vector<std::string> args = words(rest);
    const std::string a0 = args.empty() ? "" : args[0];

    const uint32_t failuresBefore = player_.failureCount();
    auto nowPlaying = [&](bool done) {
        const bool newError = player_.failureCount() != failuresBefore;

        if (!done)
            return error(newError ? player_.lastError().describe() : verb + " not possible now");

        std::string r = std::string("ok: ") + stateName(player_.state());

        if (playlist().hasCurrent())
            r += " " + playlist().current();
        if (newError)
            r += " (skipped: " + player_.lastError().describe() + ")";

        return r;
    };
    auto onOff = [&](bool& out) {
        if (a0 == "on")
            return out = true, true;
        if (a0 == "off")
            return out = false, true;

        return false;
    };

    // ---- Playback
    if (verb == "play" || verb == "start")
        return nowPlaying(player_.start());
    if (verb == "restart")
        return nowPlaying(player_.restart());
    if (verb == "pause")
        return nowPlaying(player_.pause());
    if (verb == "resume")
        return nowPlaying(player_.resume());
    if (verb == "toggle")
        return nowPlaying(player_.togglePause());
    if (verb == "stop") {
        player_.stop();
        return nowPlaying(true);
    }

    // ---- Inter-track navigation
    if (verb == "next")
        return nowPlaying(player_.next());
    if (verb == "prev" || verb == "previous")
        return nowPlaying(player_.previous());
    if (verb == "random")
        return nowPlaying(player_.selectRandom());

    if (verb == "select") {
        if (rest.empty())
            return error("select needs a track number or name");

        uint32_t n;

        if (parseCount(rest, n)) {
            if (n < 1 || n > playlist().size())
                return error("no track " + rest);

            return nowPlaying(player_.select(n - 1));
        }

        if (!player_.selectByName(rest))
            return error("no track named " + rest);

        return nowPlaying(true);
    }
    if (verb == "order") {
        if (a0 == "alpha" || a0 == "alphabetical")
            playlist().setOrder(Playlist::Order::Alphabetical);
        else if (a0 == "preset")
            playlist().setOrder(Playlist::Order::Preset);
        else if (a0 == "shuffle")
            playlist().shuffle(random_);
        else
            return error("order must be alpha, preset or shuffle");

        return std::string("ok: order ") + orderName(playlist().order());
    }
    if (verb == "list") {
        std::string r =
            "ok: " + std::to_string(playlist().size()) + " tracks (order " + orderName(playlist().order()) + ")";

        for (size_t i = 0; i < playlist().size(); i++) {
            const bool cur = playlist().currentIndex() == static_cast<int>(i);
            const Track& t = playlist().track(i);

            r += std::string("\n") + (cur ? "> " : "  ") + std::to_string(i + 1) + "  " + t.name;

            if (t.lengthMs)
                r += "  " + clock(t.lengthMs);
        }

        return r;
    }
    if (verb == "track") {
        int pos = playlist().currentIndex();

        if (!rest.empty()) {
            uint32_t n;
            pos = -1;

            if (parseCount(rest, n) && n >= 1 && n <= playlist().size())
                pos = static_cast<int>(n - 1);
            for (size_t i = 0; pos < 0 && !parseCount(rest, n) && i < playlist().size(); i++)
                if (lower(playlist().at(i)) == lower(rest))
                    pos = static_cast<int>(i);

            if (pos < 0)
                return error("no track " + rest);
        }

        if (pos < 0)
            return error("no track selected");

        const Track& t = playlist().track(static_cast<size_t>(pos));

        return "ok: " + std::to_string(pos + 1) + " " + t.name + " | length " +
               (t.lengthMs ? clock(t.lengthMs) : "unknown") + " | index " + std::to_string(t.index + 1) +
               " | overrides " + describeOverrides(t.settings);
    }
    if (verb == "errors") {
        if (!errors_)
            return error("no error log");
        if (a0 == "clear") {
            errors_->clear();
            return "ok: errors cleared";
        }
        if (!a0.empty())
            return error("errors takes no argument except clear");

        std::string r = "ok: " + std::to_string(errors_->total()) + " errors";

        for (const LoggedError& e : errors_->recent())
            r += "\n  " + num(e.atMs / 1000.0f) + " s  " + e.error.describe();

        return r;
    }
    if (verb == "playlists") {
        if (!library_)
            return error("no playlists");

        std::string r = "ok: " + std::to_string(library_->size()) + " playlists";

        for (size_t i = 0; i < library_->size(); i++) {
            const Playlist& p = library_->at(i);
            const bool cur = &p == &playlist();

            r += std::string("\n") + (cur ? "> " : "  ") + std::to_string(p.id()) + "  " + p.name() + " (" +
                 std::to_string(p.size()) + " tracks, order " + orderName(p.order()) + ")";
        }

        return r;
    }
    if (verb == "playlist") {
        if (!library_)
            return error("no playlists");
        if (rest.empty())
            return "ok: playlist " + std::to_string(playlist().id()) + " " + playlist().name();

        const int id = library_->find(rest);

        if (id < 0)
            return error("no playlist " + rest);

        const bool done = player_.setPlaylist(library_->at(static_cast<size_t>(id)));
        const std::string r = nowPlaying(done);

        return done ? r + " (playlist " + std::to_string(id) + " " + playlist().name() + ")" : r;
    }

    // ---- Intra-track navigation
    if (verb == "fwd" || verb == "ff" || verb == "forward")
        return nowPlaying(player_.skipForward());
    if (verb == "back" || verb == "rew" || verb == "rewind")
        return nowPlaying(player_.skipBackward());

    // ---- Volume / speed / skip amount
    if (verb == "vol" || verb == "volume" || verb == "speed" || verb == "skip") {
        const Setting which = verb == "speed" ? Setting::Speed : (verb == "skip" ? Setting::Skip : Setting::Volume);
        const char* name = which == Setting::Speed ? "speed" : (which == Setting::Skip ? "skip" : "volume");
        const char* unit = which == Setting::Speed ? "x" : (which == Setting::Skip ? " s" : "%");
        Adjust op = Adjust::Set;
        float v = 0;
        std::string why;
        const int parsed = parseAdjust(args, 0, op, v, why);

        if (parsed < 0)
            return error(std::string(name) + ": " + why);
        if (parsed > 0 && !player_.adjust(which, op, v))
            return error(std::string(name) + " " + a0 + " out of range");

        return describe(name, player_.setting(which), unit);
    }

    // ---- Completion behaviour
    if (verb == "mode") {
        uint32_t n = 0;

        if (a0 == "stop" && args.size() == 1)
            player_.setCompletion(CompletionMode::Stop);
        else if (a0 == "next" && args.size() == 1)
            player_.setCompletion(CompletionMode::Next);
        else if (a0 == "loop" && args.size() == 1)
            player_.setCompletion(CompletionMode::LoopForever);
        else if (a0 == "loop" && args.size() == 2 && parseCount(args[1], n) && n > 0)
            player_.setCompletion(CompletionMode::LoopCount, n);
        else
            return error("mode must be stop, loop, loop <times> or next");

        return "ok: mode " + modeName(player_);
    }
    if (verb == "wrap") {
        bool on;

        if (!onOff(on))
            return error("wrap on|off");

        player_.setWrapPlaylist(on);

        return std::string("ok: wrap ") + (on ? "on" : "off");
    }
    if (verb == "output") {
        if (args.empty())
            return std::string("ok: output ") + layoutName(player_.layout());

        Layout l;

        if (args.size() != 1 || !parseLayout(args[0], l))
            return error("output mono|stereo");

        player_.setLayout(l);

        return std::string("ok: output ") + layoutName(l);
    }
    if (verb == "volreset") {
        bool on;

        if (!onOff(on))
            return error("volreset on|off");

        player_.setResetVolumeOnComplete(on);

        return std::string("ok: volreset ") + (on ? "on" : "off");
    }

    // ---- Info
    if (verb == "status") {
        std::string r = std::string("ok: ") + stateName(player_.state());

        if (playlist().hasCurrent()) {
            r += " " + playlist().current() + " (" + std::to_string(playlist().currentIndex() + 1) + "/" +
                 std::to_string(playlist().size()) + ")";

            if (player_.state() != PlayState::Idle) {
                r += " " + clock(player_.positionMs());

                if (player_.durationMs())
                    r += "/" + clock(player_.durationMs());
            }
        }

        r += " | volume " + num(player_.setting(Setting::Volume).value()) + "%";
        r += " | speed " + num(player_.setting(Setting::Speed).value()) + "x";
        r += " | skip " + num(player_.setting(Setting::Skip).value()) + " s";
        r += " | mode " + modeName(player_);
        r += std::string(" | order ") + orderName(playlist().order());
        r += std::string(" | wrap ") + (player_.wrapPlaylist() ? "on" : "off");
        r += std::string(" | volreset ") + (player_.resetVolumeOnComplete() ? "on" : "off");
        r += std::string(" | output ") + layoutName(player_.layout());

        return r;
    }

    if (verb == "help" || verb == "?")
        return panel_ ? std::string(kHelp) + kHelpButtons : kHelp;

    if (verb == "version")
        return "ok: version " + version_;

    if (verb == "ping")
        return "ok: pong";

    // ---- Buttons and LEDs
    if (verb == "led" || verb == "leds" || verb == "pattern" || verb == "patterns" || verb == "buttons") {
        if (!panel_)
            return error("this board has no buttons");
        if (verb == "buttons")
            return buttonsCommand();

        if (verb == "patterns") {
            std::string r = "ok: " + std::to_string(panel_->patterns.size()) + " patterns";

            for (int id = 1; id <= panel_->patterns.size(); id++)
                r += "\n  " + describePattern(panel_->patterns.at(id));

            return r;
        }

        if (verb == "pattern")
            return patternCommand(args);

        return ledCommand(args);
    }

    return error("unknown command '" + verb + "' (try help)");
}

std::string CommandProcessor::buttonsCommand() {
    std::string r = "ok: " + std::to_string(panel_->buttons.size()) + " buttons";

    for (size_t i = 0; i < panel_->buttons.size(); i++) {
        const ButtonDef& b = panel_->buttons[i];

        r += "\n  p" + std::to_string(b.port) + "  switch gpio" + std::to_string(b.switchGpio);
        r += b.ledGpio >= 0 ? ", LED gpio" + std::to_string(b.ledGpio) : ", no LED";
        r += "  " + buttonLabel(b) + ": press " + actionName(b.press) + ", hold " +
             (b.hold == Action::None ? std::string("= press") : actionName(b.hold));
        r += "  | LED " + panel_->leds.describe(i);

        const ButtonDetector& s = panel_->switches[i];
        const uint32_t now = panel_->now();

        if (s.pressed()) {
            r += "  | switch pressed " + std::to_string(s.heldMs(now)) + " ms" + (s.holding() ? ", holding" : "");
        } else {
            r += "  | switch released";

            if (s.lastHeldMs())
                r += " (last press " + std::to_string(s.lastHeldMs()) + " ms)";
        }
    }

    return r;
}

std::string CommandProcessor::ledCommand(const std::vector<std::string>& args) {
    if (args.size() < 2)
        return error("led <buttons> on|off|toggle|bright|pattern|sync|status (try help)");

    std::string why;
    const std::vector<size_t> sel = selectButtons(panel_->buttons, args[0], why);

    if (sel.empty())
        return error(why);

    LedController& leds = panel_->leds;
    const std::string& action = args[1];

    auto status = [&](bool showBrightness) {
        std::string r = "ok: " + std::to_string(sel.size()) + " LED(s)";

        for (size_t i : sel) {
            const ButtonDef& b = panel_->buttons[i];

            r += "\n  p" + std::to_string(b.port) + " " + buttonLabel(b) + ": ";

            if (showBrightness) {
                const Adjustable& a = leds.brightness(i);

                r += "brightness " + num(a.value()) + "% (min " + num(a.min()) + ", max " + num(a.max()) + ", step " +
                     num(a.step()) + ", default " + num(a.defaultValue()) + ")";
            } else {
                r += leds.describe(i);
            }
        }

        return r;
    };

    if (action == "on" && args.size() == 2)
        return leds.on(sel), status(false);
    if (action == "off" && args.size() == 2)
        return leds.off(sel), status(false);
    if (action == "status" && args.size() == 2)
        return status(false);

    if (action == "sync" && args.size() == 3) {
        if (args[2] != "on" && args[2] != "off")
            return error("sync on|off");

        leds.setSync(sel, args[2] == "on");

        return status(false);
    }
    if (action == "toggle") {
        const std::string mode = args.size() > 2 ? args[2] : "onoff";
        ToggleMode m;

        if (mode == "onoff" || mode == "on/off")
            m = ToggleMode::OnOff;
        else if (mode == "maxoff" || mode == "max/off")
            m = ToggleMode::MaxOff;
        else if (mode == "maxmin" || mode == "max/min")
            m = ToggleMode::MaxMin;
        else
            return error("toggle mode must be onoff, maxoff or maxmin");

        leds.toggle(sel, m);

        return status(false);
    }
    if (action == "bright" || action == "brightness") {
        Adjust op = Adjust::Set;
        float v = 0;
        const int parsed = parseAdjust(args, 2, op, v, why);

        if (parsed < 0)
            return error("brightness: " + why);
        if (parsed > 0 && !leds.adjustBrightness(sel, op, v))
            return error("brightness " + args[2] + " out of range");

        return status(true);
    }
    if (action == "pattern" && args.size() == 3) {
        const int id = panel_->patterns.find(args[2]);

        if (id < 0)
            return error("no pattern " + args[2] + " (see patterns)");

        leds.setPattern(sel, id, panel_->now());

        return status(false);
    }

    return error("unknown led action '" + action + "' (try help)");
}

std::string CommandProcessor::patternCommand(const std::vector<std::string>& args) {
    if (args.empty())
        return error("pattern <name|id> [parameters] (try help)");

    const std::string& name = args[0];

    if (args.size() == 1) {
        const int id = panel_->patterns.find(name);

        if (id < 0)
            return error("no pattern " + name + " (see patterns)");

        return "ok: " + describePattern(panel_->patterns.at(id));
    }

    PatternUpdate u;

    for (size_t i = 1; i < args.size(); i += 2) {
        const std::string& key = args[i];

        if (i + 1 >= args.size())
            return error(key + " needs a value");

        const std::string& val = args[i + 1];
        uint32_t ms;
        float f;
        Shape s;

        if (key == "rise" || key == "high" || key == "fall" || key == "low") {
            if (!parseCount(val, ms))
                return error(key + " must be a whole number of ms");

            if (key == "rise")
                u.riseMs = ms;
            else if (key == "high")
                u.highMs = ms;
            else if (key == "fall")
                u.fallMs = ms;
            else
                u.lowMs = ms;
        } else if (key == "shape" || key == "rise-shape" || key == "fade-in" || key == "fall-shape" ||
                   key == "fade-out") {
            if (!parseShape(val, s))
                return error("unknown shape '" + val + "'");

            if (key != "fall-shape" && key != "fade-out")
                u.riseShape = s;
            if (key != "rise-shape" && key != "fade-in")
                u.fallShape = s;
        } else if (key == "ramps") {
            if (val == "in" || val == "include" || val == "inside")
                u.rampsInHighLow = true;
            else if (val == "out" || val == "exclude" || val == "outside")
                u.rampsInHighLow = false;
            else
                return error("ramps in|out");
        } else if (key == "period") {
            if (!parseFloat(val, f))
                return error("period must be a number of ms");

            u.periodMs = f;
        } else if (key == "freq" || key == "frequency" || key == "hz") {
            if (!parseFloat(val, f))
                return error("frequency must be a number of Hz");

            u.frequencyHz = f;
        } else if (key == "type") {
            if (val == "wave")
                u.kind = PatternKind::Wave;
            else if (val == "flicker")
                u.kind = PatternKind::Flicker;
            else
                return error("type wave|flicker");
        } else {
            return error("unknown pattern parameter '" + key + "'");
        }
    }

    std::string why;
    const int id = panel_->patterns.update(name, u, why);

    if (id < 0)
        return error(why);

    return "ok: " + describePattern(panel_->patterns.at(id));
}

} // namespace darko
