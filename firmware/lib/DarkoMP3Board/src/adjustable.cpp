// adjustable.cpp

// Adjustable: set, up, down, reset and min/max/step/default changes, keeping the value in range.

#include "adjustable.h"

#include <algorithm>
#include <cmath>

namespace darko {
namespace {

// Snap to 1e-4 so repeated fractional steps (0.1 + 0.1 + ...) don't drift.
float tidy(float v) { return std::round(v * 10000.0f) / 10000.0f; }

float clampTo(float v, float lo, float hi) { return v < lo ? lo : (v > hi ? hi : v); }

} // namespace

Adjustable::Adjustable(float min, float max, float step, float defaultValue) {
    if (min > max)
        std::swap(min, max);

    min_ = min;
    max_ = max;
    step_ = step > 0 ? step : (max > min ? (max - min) / 10.0f : 1.0f);
    default_ = clampTo(defaultValue, min_, max_);
    value_ = default_;
}

float Adjustable::set(float v) { return value_ = tidy(clampTo(v, min_, max_)); }
float Adjustable::up() { return set(value_ + step_); }
float Adjustable::down() { return set(value_ - step_); }
float Adjustable::reset() { return value_ = default_; }

bool Adjustable::setMin(float v) {
    if (v > max_)
        return false;

    min_ = v;
    default_ = clampTo(default_, min_, max_);

    set(value_);

    return true;
}

bool Adjustable::setMax(float v) {
    if (v < min_)
        return false;

    max_ = v;
    default_ = clampTo(default_, min_, max_);

    set(value_);

    return true;
}

bool Adjustable::setStep(float v) {
    if (!(v > 0))
        return false;

    step_ = v;

    return true;
}

bool Adjustable::setDefault(float v) {
    default_ = tidy(clampTo(v, min_, max_));

    return true;
}

} // namespace darko
