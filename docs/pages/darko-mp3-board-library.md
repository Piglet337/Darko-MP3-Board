# Darko MP3 Board: DarkoMP3Board library

All the player logic, in [firmware/lib/DarkoMP3Board/](../../firmware/lib/DarkoMP3Board/): plain C++11 with no Arduino dependencies, so the same code runs on the ESP32 and in the unit tests on the PC ([tests](tests.md), [TDD workflow](tdd-workflow.md)). The ESP32 glue in `firmware/Darko_MP3_Firmware_Source/` connects it to the SD card, the I2S driver, the buttons and the LEDs ([firmware](firmware.md)).

PlatformIO finds it in `firmware/lib/` through its [library.properties](../../firmware/lib/DarkoMP3Board/library.properties). Sources include each other by file name (`#include "player_controller.h"`).

## Modules

One file pair per object, in `src/`:

| Module | Responsibility |
|---|---|
| `error`, `error_log` | Error codes and definitions; recent errors, count, handler ([codes](user-guide.md#serial-console)) |
| `track`, `track_settings` | One `.wav` (name, length, alphabetical index); per-track overrides from `tracks.ini` |
| `playlist`, `library` | ID, name, track list, play order, selection; every track plus one playlist per `.m3u` |
| `adjustable` | Volume, speed and skip settings: value, min, max, step, default |
| `player_modes`, `player_info`, `player_controller` | Play state and loop modes; a snapshot of the player; playback, navigation, end-of-track modes |
| `audio_format`, `speaker_layout` | WAV headers, sample conversion, timing; mono/stereo output and downmixing |
| `button_detector`, `buttons` | Debounce, press, hold, release, held time; actions, groups, button selection |
| `led_shape`, `led_pattern`, `led_pattern_library`, `led_controller` | Fade shapes; one pattern; built-in and custom patterns; per-LED brightness, toggles, patterns, sync |
| `commands` | The serial console |
| `opt` | Optional values |

The class diagrams are in [firmware design](firmware-design.md#class-diagrams).
