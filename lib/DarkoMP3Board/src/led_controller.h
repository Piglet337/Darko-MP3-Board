// led_controller.h

// Per-LED state: on/off, toggle modes, brightness ranges, patterns and pattern sync.

#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "adjustable.h"
#include "led_pattern_library.h"
#include "player_controller.h" // Adjust
#include "playlist.h"          // RandomFn

namespace darko {

enum class ToggleMode {
    OnOff,  // current brightness <-> off
    MaxOff, // max brightness <-> off
    MaxMin, // max brightness <-> min brightness
};

struct BrightnessSettings {
    float min = 0;           // %
    float max = 100;         // %
    float step = 10;         // %
    float defaultValue = 50; // %
};

/* Brightness, toggles and patterns for N button LEDs. Every operation takes
 * a selection (indices, e.g. from selectButtons); out-of-range ones are ignored. */
class LedController {
public:
    LedController(size_t count, const PatternLibrary& patterns, RandomFn random,
                  const BrightnessSettings& s = BrightnessSettings());

    size_t size() const { return leds_.size(); }

    void on(const std::vector<size_t>& sel); // steady at current brightness
    void off(const std::vector<size_t>& sel);
    void toggle(const std::vector<size_t>& sel, ToggleMode mode);
    // All-or-nothing: if the change is invalid for any selected LED, none change.
    bool adjustBrightness(const std::vector<size_t>& sel, Adjust op, float value = 0);
    bool setPattern(const std::vector<size_t>& sel, int patternId, uint32_t nowMs);
    /* Synced (default): pattern phase follows one global clock, so LEDs on the
	 * same pattern line up even if one left it and came back. Unsynced: the
	 * pattern starts from its beginning whenever it is set on that LED. */
    void setSync(const std::vector<size_t>& sel, bool synced);
    bool synced(size_t i) const { return leds_[i].sync; }

    float level(size_t i, uint32_t nowMs); // output, % (0-100)
    const Adjustable& brightness(size_t i) const { return leds_[i].brightness; }
    std::string describe(size_t i) const;

private:
    std::string describeOutput(size_t i) const;
    enum class Source { Off, Current, Max, Min, Pattern };
    struct Led {
        explicit Led(const BrightnessSettings& s) : brightness(s.min, s.max, s.step, s.defaultValue) {}
        Adjustable brightness;
        Source source = Source::Off;
        int pattern = 0;           // pattern ID
        uint32_t patternStart = 0; // ms timestamp
        uint32_t flickerUntil = 0; // ms timestamp
        float flickerLevel = 0;    // %
        bool flickerStarted = false;
        bool sync = true;
    };

    const PatternLibrary& patterns_;
    RandomFn random_;
    std::vector<Led> leds_;
};

} // namespace darko
