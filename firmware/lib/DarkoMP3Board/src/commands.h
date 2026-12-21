// commands.h

// Serial console: parses text commands and runs them on the player, playlist, buttons and LEDs.

#pragma once

#include <string>

#include <vector>

#include "button_panel.h"
#include "error_log.h"
#include "library.h"
#include "player_controller.h"

namespace darko {

/* Text command console (serial). execute() returns a reply starting with
 * "ok" or "error", or "" for a blank line. Type "help" for the list.
 * panel is optional (the Peripheral board has none); without it the button/LED commands
 * report an error and help leaves them out. */
class CommandProcessor {
public:
    CommandProcessor(PlayerController& player, RandomFn random, ButtonPanel* panel = nullptr,
                     Library* library = nullptr);
    std::string execute(const std::string& line);

    // Error log shown by the "errors" command.
    void setErrorLog(ErrorLog* log) { errors_ = log; }

    // Firmware version shown by the "version" command.
    void setVersion(const std::string& version) { version_ = version; }

private:
    std::string ledCommand(const std::vector<std::string>& args);
    std::string patternCommand(const std::vector<std::string>& args);
    std::string buttonsCommand();
    Playlist& playlist() { return player_.playlist(); }

    PlayerController& player_;
    RandomFn random_;
    ButtonPanel* panel_;
    Library* library_;
    ErrorLog* errors_ = nullptr;
    std::string version_ = "dev";
};

} // namespace darko
