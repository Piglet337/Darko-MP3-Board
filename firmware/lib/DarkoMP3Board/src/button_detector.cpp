// button_detector.cpp

// Button event detection: debounce, press, hold, release and held time.

#include "button_detector.h"

namespace darko {

const char* buttonEventName(ButtonEventType t) {
    switch (t) {
    case ButtonEventType::Press:
        return "press";
    case ButtonEventType::Hold:
        return "hold";
    case ButtonEventType::Release:
        return "release";
    case ButtonEventType::None:
        break;
    }

    return "none";
}

ButtonEvent ButtonDetector::update(bool raw, uint32_t now) {
    ButtonEvent e;

    if (raw != raw_) {
        raw_ = raw;
        rawChangedAt_ = now;
    }

    if (raw_ != pressed_ && now - rawChangedAt_ >= debounceMs_) {
        pressed_ = raw_;

        if (pressed_) {
            pressedAt_ = rawChangedAt_;
            holdFired_ = false;
            e.type = ButtonEventType::Press;
            e.heldMs = now - pressedAt_;
        } else {
            lastHeld_ = rawChangedAt_ - pressedAt_;
            e.type = ButtonEventType::Release;
            e.heldMs = lastHeld_;
            e.wasHeld = holdFired_;
            holdFired_ = false;
        }

        return e;
    }

    if (pressed_ && !holdFired_ && now - pressedAt_ >= holdMs_) {
        holdFired_ = true;
        e.type = ButtonEventType::Hold;
        e.heldMs = now - pressedAt_;
    }

    return e;
}

} // namespace darko
