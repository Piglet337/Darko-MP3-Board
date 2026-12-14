// led_pattern_library.h

// The LED pattern library: built-in patterns plus custom ones, created and changed by name or ID.

#pragma once

#include <string>
#include <vector>

#include "led_pattern.h"
#include "opt.h"

namespace darko {

// A partial change to a pattern; only the fields that are set are applied.
struct PatternUpdate {
    Opt<PatternKind> kind;
    Opt<uint32_t> riseMs; // ms
    Opt<uint32_t> highMs; // ms
    Opt<uint32_t> fallMs; // ms
    Opt<uint32_t> lowMs;  // ms
    Opt<Shape> riseShape;
    Opt<Shape> fallShape;
    Opt<bool> rampsInHighLow;
    Opt<float> periodMs;    // ms (give this or frequencyHz)
    Opt<float> frequencyHz; // Hz (give this or periodMs)
};

/* Built-in patterns (1 pulse, 2 blink, 3 bounce, 4 flicker) plus custom ones.
 * IDs are 1-based. */
class PatternLibrary {
public:
    PatternLibrary();

    int size() const { return static_cast<int>(patterns_.size()); }
    const LedPattern& at(int id) const { return patterns_[id - 1]; }
    int find(const std::string& nameOrId) const; // -1 if missing

    /* Applies u to the named pattern, creating a custom pattern if the name is
	 * new. If a period/frequency is given with times, they must agree, or the
	 * change is cancelled; given alone, it scales the existing times.
	 * Returns the pattern ID, or -1 with err set. */
    int update(const std::string& nameOrId, const PatternUpdate& u, std::string& err);

private:
    std::vector<LedPattern> patterns_;
};

} // namespace darko
