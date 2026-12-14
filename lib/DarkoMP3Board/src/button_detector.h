// button_detector.h

// Debounced button input: press, hold and release events and how long the button is held.

#pragma once

#include <cstdint>

namespace darko {

enum class ButtonEventType { None, Press, Hold, Release };
const char* buttonEventName(ButtonEventType t);

struct ButtonEvent {
    ButtonEventType type = ButtonEventType::None;
    uint32_t heldMs = 0;  // ms since the press edge (Release: the whole press)
    bool wasHeld = false; // Release: the hold threshold was reached during this press
};

/* Debounces one button and reports its events. Feed it the raw level
 * (true = pressed) as often as possible. Held times are measured from the
 * first edge, so the debounce delay isn't added to them. */
class ButtonDetector {
public:
    explicit ButtonDetector(uint32_t debounceMs = 30, uint32_t holdMs = 1000)
        : debounceMs_(debounceMs), holdMs_(holdMs) {}

    ButtonEvent update(bool rawPressed, uint32_t nowMs);

    bool pressed() const { return pressed_; }
    bool holding() const { return pressed_ && holdFired_; }
    uint32_t heldMs(uint32_t nowMs) const { return pressed_ ? nowMs - pressedAt_ : 0; }
    uint32_t lastHeldMs() const { return lastHeld_; } // length of the last finished press

private:
    uint32_t debounceMs_;       // ms
    uint32_t holdMs_;           // ms
    uint32_t rawChangedAt_ = 0; // ms timestamp
    uint32_t pressedAt_ = 0;    // ms timestamp
    uint32_t lastHeld_ = 0;     // ms
    bool raw_ = false;
    bool pressed_ = false;
    bool holdFired_ = false;
};

} // namespace darko
