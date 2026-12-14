// led_pattern.h

// One LED pattern: kind, timing (rise, high, fall, low), fade shapes, and its wave level over time.

#pragma once

#include <cstdint>
#include <string>

#include "led_shape.h"

namespace darko {

enum class PatternKind {
    Wave,    // rise -> high -> fall -> low, repeating
    Flicker, // random level, held for a random time in [lowMs, highMs]
};

/* One cycle: rise (min->max), high (at max), fall (max->min), low (at min).
 * With rampsInHighLow the rise is counted inside highMs and the fall inside
 * lowMs, so the cycle is just highMs + lowMs. */
struct PatternParams {
    PatternKind kind = PatternKind::Wave;
    uint32_t riseMs = 0;   // ms
    uint32_t highMs = 500; // ms
    uint32_t fallMs = 0;   // ms
    uint32_t lowMs = 500;  // ms
    Shape riseShape = Shape::Linear;
    Shape fallShape = Shape::Linear;
    bool rampsInHighLow = false;
};

uint32_t cycleMs(const PatternParams& p);
// Level of a Wave pattern at time t (ms since the pattern started): 0 = min, 1 = max.
float waveLevel(const PatternParams& p, uint32_t tMs);

// One LED pattern: its ID (1-based), name and timing.
struct LedPattern {
    std::string name;
    PatternParams params;
    int id; // 1-based
};

std::string describePattern(const LedPattern& p);

} // namespace darko
