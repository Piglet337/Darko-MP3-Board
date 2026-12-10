#pragma once

#include <Arduino.h>

// Debounced active-low push button with short/long press detection.
// ShortPress fires on release; LongPress fires once while still held.
class Button {
 public:
  enum class Event { None, ShortPress, LongPress };

  Button(int pin, uint32_t debounceMs, uint32_t longPressMs)
      : pin_(pin), debounceMs_(debounceMs), longPressMs_(longPressMs) {}

  void begin() { pinMode(pin_, INPUT_PULLUP); }

  Event poll(uint32_t nowMs) {
    const bool raw = digitalRead(pin_) == LOW;
    if (raw != rawLast_) {
      rawLast_ = raw;
      lastChangeMs_ = nowMs;
    }

    if (nowMs - lastChangeMs_ >= debounceMs_ && raw != pressed_) {
      pressed_ = raw;
      if (pressed_) {
        pressedAtMs_ = nowMs;
        longFired_ = false;
      } else if (!longFired_) {
        return Event::ShortPress;
      }
    }

    if (pressed_ && !longFired_ && nowMs - pressedAtMs_ >= longPressMs_) {
      longFired_ = true;
      return Event::LongPress;
    }
    return Event::None;
  }

 private:
  int pin_;
  uint32_t debounceMs_;
  uint32_t longPressMs_;
  bool rawLast_ = false;
  bool pressed_ = false;
  bool longFired_ = false;
  uint32_t lastChangeMs_ = 0;
  uint32_t pressedAtMs_ = 0;
};
