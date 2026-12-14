// button_panel.h

/* The board's LED buttons in one place: definitions, switch states, the LED pattern library and the
 * LED states. */

#pragma once

#include <functional>
#include <utility>
#include <vector>

#include "buttons.h"
#include "led_controller.h"
#include "led_pattern_library.h"

namespace darko {

/* The board's LED buttons: their definitions, switch states, the pattern
 * library and the LED states. now() supplies the time in ms (millis() on the board). */
struct ButtonPanel {
    ButtonPanel(std::vector<ButtonDef> defs, RandomFn random, std::function<uint32_t()> clock,
                const BrightnessSettings& brightness = BrightnessSettings(), uint32_t debounceMs = 30,
                uint32_t holdMs = 1000)
        : buttons(std::move(defs)), switches(buttons.size(), ButtonDetector(debounceMs, holdMs)),
          leds(buttons.size(), patterns, std::move(random), brightness), now(std::move(clock)) {}

    // Feeds switch i its raw level (true = pressed) and returns any event.
    ButtonEvent feed(size_t i, bool rawPressed) { return switches[i].update(rawPressed, now()); }

    std::vector<ButtonDef> buttons;
    std::vector<ButtonDetector> switches;
    PatternLibrary patterns;
    LedController leds;
    std::function<uint32_t()> now;
};

} // namespace darko
