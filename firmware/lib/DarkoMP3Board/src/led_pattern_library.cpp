// led_pattern_library.cpp

// Built-in LED patterns and the rules for creating and changing patterns.

#include "led_pattern_library.h"

#include <cctype>
#include <cmath>
#include <cstdlib>

namespace darko {

namespace {

std::string lower(std::string s) {
    for (char& c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));

    return s;
}

bool isNumber(const std::string& s) { return !s.empty() && s.find_first_not_of("0123456789") == std::string::npos; }

PatternParams make(uint32_t rise, uint32_t high, uint32_t fall, uint32_t low, Shape riseShape, Shape fallShape,
                   PatternKind kind = PatternKind::Wave) {
    PatternParams p;
    p.kind = kind;
    p.riseMs = rise;
    p.highMs = high;
    p.fallMs = fall;
    p.lowMs = low;
    p.riseShape = riseShape;
    p.fallShape = fallShape;

    return p;
}

} // namespace

// ---- Library --------------------------------------------------------------

PatternLibrary::PatternLibrary() {
    patterns_.push_back(
        {"pulse", make(1000, 0, 1000, 0, Shape::EaseInOut, Shape::EaseInOut), static_cast<int>(patterns_.size()) + 1});
    patterns_.push_back(
        {"blink", make(0, 500, 0, 500, Shape::Linear, Shape::Linear), static_cast<int>(patterns_.size()) + 1});
    patterns_.push_back(
        {"bounce", make(400, 0, 800, 200, Shape::EaseOut, Shape::Bounce), static_cast<int>(patterns_.size()) + 1});
    patterns_.push_back({"flicker", make(0, 150, 0, 40, Shape::Linear, Shape::Linear, PatternKind::Flicker),
                         static_cast<int>(patterns_.size()) + 1});
}

int PatternLibrary::find(const std::string& nameOrId) const {
    if (isNumber(nameOrId)) {
        const int id = std::atoi(nameOrId.c_str());
        return id >= 1 && id <= size() ? id : -1;
    }

    const std::string want = lower(nameOrId);

    for (int i = 0; i < size(); i++)
        if (lower(patterns_[i].name) == want)
            return i + 1;

    return -1;
}

int PatternLibrary::update(const std::string& nameOrId, const PatternUpdate& u, std::string& err) {
    const int id = find(nameOrId);

    if (id < 0 && (nameOrId.empty() || isNumber(nameOrId))) {
        err = "no pattern " + nameOrId + " (give a name to create one)";

        return -1;
    }

    PatternParams p = id > 0 ? at(id).params : PatternParams();

    if (u.periodMs.has && u.frequencyHz.has) {
        err = "give a period or a frequency, not both";
        return -1;
    }

    float target = 0;

    if (u.frequencyHz.has) {
        if (!(u.frequencyHz.value > 0)) {
            err = "frequency must be above 0";
            return -1;
        }

        target = 1000.0f / u.frequencyHz.value;
    }
    if (u.periodMs.has) {
        if (!(u.periodMs.value > 0)) {
            err = "period must be above 0";
            return -1;
        }

        target = u.periodMs.value;
    }

    if (u.kind.has)
        p.kind = u.kind.value;
    if (u.riseMs.has)
        p.riseMs = u.riseMs.value;
    if (u.highMs.has)
        p.highMs = u.highMs.value;
    if (u.fallMs.has)
        p.fallMs = u.fallMs.value;
    if (u.lowMs.has)
        p.lowMs = u.lowMs.value;
    if (u.riseShape.has)
        p.riseShape = u.riseShape.value;
    if (u.fallShape.has)
        p.fallShape = u.fallShape.value;
    if (u.rampsInHighLow.has)
        p.rampsInHighLow = u.rampsInHighLow.value;

    const bool timesGiven = u.riseMs.has || u.highMs.has || u.fallMs.has || u.lowMs.has;

    if (p.kind == PatternKind::Flicker) {
        if (target > 0) {
            err = "flicker has no period; set its low/high hold times";
            return -1;
        }
    } else {
        if (p.rampsInHighLow && (p.highMs < p.riseMs || p.lowMs < p.fallMs)) {
            err = "with ramps included, high must be >= rise and low must be >= fall";

            return -1;
        }
        if (target > 0) {
            const uint32_t sum = cycleMs(p);

            if (timesGiven) {
                if (std::fabs(float(sum) - target) > 0.5f) {
                    char buf[96];

                    std::snprintf(buf, sizeof buf, "times add up to %u ms but the period is %.0f ms; nothing changed",
                                  static_cast<unsigned>(sum), target);

                    err = buf;

                    return -1;
                }
            } else {
                if (!sum) {
                    err = "pattern has no times to scale";
                    return -1;
                }

                const float k = target / sum;
                p.riseMs = static_cast<uint32_t>(std::lround(p.riseMs * k));
                p.highMs = static_cast<uint32_t>(std::lround(p.highMs * k));
                p.fallMs = static_cast<uint32_t>(std::lround(p.fallMs * k));
                p.lowMs = static_cast<uint32_t>(std::lround(p.lowMs * k));
            }
        }
    }

    if (id > 0) {
        patterns_[id - 1].params = p;
        return id;
    }

    patterns_.push_back({nameOrId, p, static_cast<int>(patterns_.size()) + 1});

    return size();
}

} // namespace darko
