// led_controller.cpp

// LED controller: brightness and toggle changes, pattern timing (synced or per LED) and flicker.

#include "led_controller.h"

#include <cstdio>
#include <utility>

namespace darko {
namespace {

bool applyAdjust(Adjustable& a, Adjust op, float v) {
    switch (op) {
    case Adjust::Set: {
        a.set(v);
        return true;
    }
    case Adjust::Up: {
        a.up();
        return true;
    }
    case Adjust::Down: {
        a.down();
        return true;
    }
    case Adjust::Reset: {
        a.reset();
        return true;
    }
    case Adjust::SetMin:
        return a.setMin(v);
    case Adjust::SetMax:
        return a.setMax(v);
    case Adjust::SetStep:
        return a.setStep(v);
    case Adjust::SetDefault:
        return a.setDefault(v);
    }

    return false;
}

std::string pct(float v) {
    char buf[16];

    std::snprintf(buf, sizeof buf, "%g%%", v);

    return buf;
}

} // namespace

LedController::LedController(size_t count, const PatternLibrary& patterns, RandomFn random, const BrightnessSettings& s)
    : patterns_(patterns), random_(std::move(random)), leds_(count, Led(s)) {}

void LedController::on(const std::vector<size_t>& sel) {
    for (size_t i : sel)
        if (i < size())
            leds_[i].source = Source::Current;
}

void LedController::off(const std::vector<size_t>& sel) {
    for (size_t i : sel)
        if (i < size())
            leds_[i].source = Source::Off;
}

void LedController::toggle(const std::vector<size_t>& sel, ToggleMode mode) {
    for (size_t i : sel) {
        if (i >= size())
            continue;

        Source& s = leds_[i].source;

        switch (mode) {
        case ToggleMode::OnOff: {
            s = s == Source::Off ? Source::Current : Source::Off;
            break;
        }
        case ToggleMode::MaxOff: {
            s = s == Source::Max ? Source::Off : Source::Max;
            break;
        }
        case ToggleMode::MaxMin: {
            s = s == Source::Max ? Source::Min : Source::Max;
            break;
        }
        }
    }
}

bool LedController::adjustBrightness(const std::vector<size_t>& sel, Adjust op, float value) {
    for (size_t i : sel) { // dry run first

        if (i >= size())
            continue;

        Adjustable trial = leds_[i].brightness;

        if (!applyAdjust(trial, op, value))
            return false;
    }
    for (size_t i : sel)
        if (i < size())
            applyAdjust(leds_[i].brightness, op, value);

    return true;
}

bool LedController::setPattern(const std::vector<size_t>& sel, int patternId, uint32_t nowMs) {
    if (patternId < 1 || patternId > patterns_.size())
        return false;

    for (size_t i : sel) {
        if (i >= size())
            continue;

        Led& l = leds_[i];
        l.source = Source::Pattern;
        l.pattern = patternId;
        l.patternStart = nowMs;
        l.flickerStarted = false;
    }

    return true;
}

void LedController::setSync(const std::vector<size_t>& sel, bool synced) {
    for (size_t i : sel)
        if (i < size())
            leds_[i].sync = synced;
}

float LedController::level(size_t i, uint32_t nowMs) {
    if (i >= size())
        return 0;

    Led& l = leds_[i];
    const Adjustable& b = l.brightness;

    switch (l.source) {
    case Source::Off:
        return 0;
    case Source::Current:
        return b.value();
    case Source::Max:
        return b.max();
    case Source::Min:
        return b.min();
    case Source::Pattern:
        break;
    }

    const PatternParams& p = patterns_.at(l.pattern).params;
    float frac;

    if (p.kind == PatternKind::Flicker) {
        if (!l.flickerStarted || static_cast<int32_t>(nowMs - l.flickerUntil) >= 0) {
            const uint32_t lo = p.lowMs < p.highMs ? p.lowMs : p.highMs;
            const uint32_t hi = p.lowMs < p.highMs ? p.highMs : p.lowMs;
            l.flickerLevel = random_(1001) / 1000.0f;
            l.flickerUntil = nowMs + lo + random_(hi - lo + 1);
            l.flickerStarted = true;
        }

        frac = l.flickerLevel;
    } else {
        frac = waveLevel(p, l.sync ? nowMs : nowMs - l.patternStart);
    }

    return b.min() + (b.max() - b.min()) * frac;
}

std::string LedController::describe(size_t i) const {
    if (i >= size())
        return "";

    return describeOutput(i) + (leds_[i].sync ? "" : ", async");
}

std::string LedController::describeOutput(size_t i) const {
    const Led& l = leds_[i];
    const Adjustable& b = l.brightness;

    switch (l.source) {
    case Source::Off:
        return "off";
    case Source::Current:
        return "on " + pct(b.value());
    case Source::Max:
        return "max " + pct(b.max());
    case Source::Min:
        return "min " + pct(b.min());
    case Source::Pattern:
        break;
    }

    char buf[64];

    std::snprintf(buf, sizeof buf, "pattern %s (%g-%g%%)", patterns_.at(l.pattern).name.c_str(), b.min(), b.max());

    return buf;
}

} // namespace darko
