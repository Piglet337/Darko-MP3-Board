// led_pattern.cpp

// LED pattern wave timing and descriptions.

#include "led_pattern.h"

#include <cstdio>

namespace darko {

// ---- Wave timing ----------------------------------------------------------

namespace {
void plateaus(const PatternParams& p, uint32_t& high, uint32_t& low) {
    if (p.rampsInHighLow) {
        high = p.highMs > p.riseMs ? p.highMs - p.riseMs : 0;
        low = p.lowMs > p.fallMs ? p.lowMs - p.fallMs : 0;
    } else {
        high = p.highMs;
        low = p.lowMs;
    }
}
} // namespace

uint32_t cycleMs(const PatternParams& p) {
    uint32_t high;
    uint32_t low;

    plateaus(p, high, low);

    return p.riseMs + high + p.fallMs + low;
}

float waveLevel(const PatternParams& p, uint32_t tMs) {
    const uint32_t cycle = cycleMs(p);

    if (!cycle)
        return 1;

    uint32_t high;
    uint32_t low;

    plateaus(p, high, low);

    uint32_t t = tMs % cycle;

    if (t < p.riseMs)
        return applyShape(p.riseShape, float(t) / p.riseMs);

    t -= p.riseMs;

    if (t < high)
        return 1;

    t -= high;

    if (t < p.fallMs)
        return 1 - applyShape(p.fallShape, float(t) / p.fallMs);

    return 0;
}

std::string describePattern(const LedPattern& pat) {
    const int id = pat.id;
    const PatternParams& p = pat.params;
    char buf[256];

    if (p.kind == PatternKind::Flicker) {
        std::snprintf(buf, sizeof buf, "%d %s: flicker, random level held %u-%u ms", id, pat.name.c_str(),
                      static_cast<unsigned>(p.lowMs), static_cast<unsigned>(p.highMs));
    } else {
        const uint32_t c = cycleMs(p);

        std::snprintf(buf, sizeof buf,
                      "%d %s: rise %u ms %s, high %u ms, fall %u ms %s, low %u ms, ramps %s high/low, "
                      "period %u ms (%.2f Hz)",
                      id, pat.name.c_str(), static_cast<unsigned>(p.riseMs), shapeName(p.riseShape),
                      static_cast<unsigned>(p.highMs), static_cast<unsigned>(p.fallMs), shapeName(p.fallShape),
                      static_cast<unsigned>(p.lowMs), p.rampsInHighLow ? "inside" : "outside", static_cast<unsigned>(c),
                      c ? 1000.0 / c : 0.0);
    }

    return buf;
}

} // namespace darko
