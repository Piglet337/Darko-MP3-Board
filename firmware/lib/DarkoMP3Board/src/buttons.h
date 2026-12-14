// buttons.h

/* Button actions and action groups, button definitions, button selectors and the event-to-action
 * mapping. */

#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <utility>
#include <vector>

#include "button_detector.h"
#include "player_controller.h"

namespace darko {

// What a button does. Names match the serial console commands.
enum class Action {
    None,
    // Playback
    Play,
    Restart,
    Pause,
    Resume,
    TogglePause,
    Stop,
    // Inter-track navigation
    Next,
    Previous,
    Random,
    // Intra-track navigation
    SkipForward,
    SkipBackward,
    SkipUp,
    SkipDown,
    SkipReset,
    // Adjustments
    VolumeUp,
    VolumeDown,
    VolumeReset,
    SpeedUp,
    SpeedDown,
    SpeedReset,
};

namespace Group {
enum : uint32_t {
    Playback = 1 << 0,
    Intertrack = 1 << 1,
    Intratrack = 1 << 2,
    Volume = 1 << 3,
    Speed = 1 << 4,
    Navigation = Intertrack | Intratrack,
    Adjustment = Volume | Speed,
};
} // namespace Group

const char* actionName(Action a);
bool parseAction(const std::string& name, Action& out);
uint32_t actionGroups(Action a);
bool performAction(Action a, PlayerController& player);

/* One LED button port (4-pin JST: switch, GND, LED+, LED-).
 * The switch of an LED button port. */
struct Button {
    int port; // silkscreen port number
    int gpio; // GPIO number
};

// The LED of an LED button port.
struct Led {
    int port; // silkscreen port number
    int gpio; // GPIO number; -1 = no LED
};

// One LED button port: its switch and its LED.
struct LedButton {
    Button button;
    Led led;

    int port() const { return button.port; }
};

struct ButtonDef {
    ButtonDef() = default;
    ButtonDef(int port, int switchGpio, int ledGpio, std::string label, Action press, Action hold)
        : port(port), switchGpio(switchGpio), ledGpio(ledGpio), label(std::move(label)), press(press), hold(hold) {}
    ButtonDef(const LedButton& b, std::string label, Action press, Action hold)
        : ButtonDef(b.port(), b.button.gpio, b.led.gpio, std::move(label), press, hold) {}

    int port = 0;                // silkscreen port number
    int switchGpio = -1;         // GPIO number
    int ledGpio = -1;            // GPIO number; -1 = no LED
    std::string label;           // function label; "" = name of the press action
    Action press = Action::None; // short press
    Action hold = Action::None;  // long press (Action::None = same as press)
};

std::string buttonLabel(const ButtonDef& b);

/* Picks buttons by a comma-separated selector. Each item is one of:
 *   all | p<N> / port<N> | p<A>-<B> | g<N> / gpio<N> (switch or LED pin)
 *   group: playback, navigation, intertrack, intratrack, adjustment, volume, speed
 *   a function label (e.g. play, next, vol_up)
 * Returns sorted indices into defs; empty with err set if anything didn't match. */
std::vector<size_t> selectButtons(const std::vector<ButtonDef>& defs, const std::string& selector, std::string& err);

/* What a button event triggers: Hold -> the hold action (or the press action
 * if it has none); Release without a hold -> the press action; else None. */
Action actionForEvent(const ButtonDef& b, const ButtonEvent& e);

} // namespace darko
