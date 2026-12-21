// config.h

/* Board configuration: pins, the button table, LED PWM settings, volume/speed/skip/brightness ranges
 * and file names. Pins must match hardware/README.md. */

#pragma once

#include <Arduino.h>

#include <vector>

#include "buttons.h"

#ifndef FW_VERSION
#define FW_VERSION "dev"
#endif

/* DARKO_PERIPHERAL (env darko_peripheral): the MP3_Board_Peripheral, controlled by a BrightSign over
 * USB serial. It has no button ports: the button table is empty, the console gets no button panel,
 * and the Wi-Fi/Bluetooth radio is never started. See docs/pages/peripheral.md. */
#ifndef DARKO_PERIPHERAL
#define DARKO_PERIPHERAL 0
#endif

/* Pin choices avoid ESP32-S3 strapping pins (0, 3, 45, 46), USB (19, 20) and
 * the octal-PSRAM pins (35-37) used on N8R8/N16R8 modules. That leaves 27 GPIOs:
 * 3 for I2S, 4 for the microSD card and 20 for 10 LED buttons (switch + LED each),
 * the most the board takes without resistor-ID button expansion. */
namespace cfg {

// ESP32-S3 GPIO numbers (GPIO 22-25 don't exist on the S3).
enum Gpio : int {
    GPIO_NONE = -1,
    GPIO_0 = 0,
    GPIO_1 = 1,
    GPIO_2 = 2,
    GPIO_3 = 3,
    GPIO_4 = 4,
    GPIO_5 = 5,
    GPIO_6 = 6,
    GPIO_7 = 7,
    GPIO_8 = 8,
    GPIO_9 = 9,
    GPIO_10 = 10,
    GPIO_11 = 11,
    GPIO_12 = 12,
    GPIO_13 = 13,
    GPIO_14 = 14,
    GPIO_15 = 15,
    GPIO_16 = 16,
    GPIO_17 = 17,
    GPIO_18 = 18,
    GPIO_19 = 19,
    GPIO_20 = 20,
    GPIO_21 = 21,
    GPIO_26 = 26,
    GPIO_27 = 27,
    GPIO_28 = 28,
    GPIO_29 = 29,
    GPIO_30 = 30,
    GPIO_31 = 31,
    GPIO_32 = 32,
    GPIO_33 = 33,
    GPIO_34 = 34,
    GPIO_35 = 35,
    GPIO_36 = 36,
    GPIO_37 = 37,
    GPIO_38 = 38,
    GPIO_39 = 39,
    GPIO_40 = 40,
    GPIO_41 = 41,
    GPIO_42 = 42,
    GPIO_43 = 43,
    GPIO_44 = 44,
    GPIO_45 = 45,
    GPIO_46 = 46,
    GPIO_47 = 47,
    GPIO_48 = 48,
};

/* ESP32-S3-WROOM-1 module pins (U1), each set to the GPIO it carries.
 * Power and ground pins (1-3, 40, 41) aren't listed. */
enum ModulePin : int {
    PIN_4 = GPIO_4,
    PIN_5 = GPIO_5,
    PIN_6 = GPIO_6,
    PIN_7 = GPIO_7,
    PIN_8 = GPIO_15,
    PIN_9 = GPIO_16,
    PIN_10 = GPIO_17,
    PIN_11 = GPIO_18,
    PIN_12 = GPIO_8,
    PIN_13 = GPIO_19,
    PIN_14 = GPIO_20,
    PIN_15 = GPIO_3,
    PIN_16 = GPIO_46,
    PIN_17 = GPIO_9,
    PIN_18 = GPIO_10,
    PIN_19 = GPIO_11,
    PIN_20 = GPIO_12,
    PIN_21 = GPIO_13,
    PIN_22 = GPIO_14,
    PIN_23 = GPIO_21,
    PIN_24 = GPIO_47,
    PIN_25 = GPIO_48,
    PIN_26 = GPIO_45,
    PIN_27 = GPIO_0,
    PIN_28 = GPIO_35,
    PIN_29 = GPIO_36,
    PIN_30 = GPIO_37,
    PIN_31 = GPIO_38,
    PIN_32 = GPIO_39,
    PIN_33 = GPIO_40,
    PIN_34 = GPIO_41,
    PIN_35 = GPIO_42,
    PIN_36 = GPIO_44,
    PIN_37 = GPIO_43,
    PIN_38 = GPIO_2,
    PIN_39 = GPIO_1,
};

// LED button switches, by silkscreen port (p1-p10).
constexpr darko::Button BUTTON_1{1, GPIO_7};
constexpr darko::Button BUTTON_2{2, GPIO_16};
constexpr darko::Button BUTTON_3{3, GPIO_18};
constexpr darko::Button BUTTON_4{4, GPIO_9};
constexpr darko::Button BUTTON_5{5, GPIO_21};
constexpr darko::Button BUTTON_6{6, GPIO_39};
constexpr darko::Button BUTTON_7{7, GPIO_41};
constexpr darko::Button BUTTON_8{8, GPIO_1};
constexpr darko::Button BUTTON_9{9, GPIO_38};   // DevKitC-1 v1.1: also its RGB LED data pin
constexpr darko::Button BUTTON_10{10, GPIO_44}; // UART0 RX: custom PCB only (see buttonTable)

/* LED button LEDs, by silkscreen port (p1-p10). p1-p8 use the 8 LEDC PWM
 * channels, p9-p10 the sigma-delta modulator. */
constexpr darko::Led LED_1{1, GPIO_15};
constexpr darko::Led LED_2{2, GPIO_17};
constexpr darko::Led LED_3{3, GPIO_8};
constexpr darko::Led LED_4{4, GPIO_14};
constexpr darko::Led LED_5{5, GPIO_47};
constexpr darko::Led LED_6{6, GPIO_40};
constexpr darko::Led LED_7{7, GPIO_42};
constexpr darko::Led LED_8{8, GPIO_2};
constexpr darko::Led LED_9{9, GPIO_48};   // DevKitC-1 v1.0: also its RGB LED data pin
constexpr darko::Led LED_10{10, GPIO_43}; // UART0 TX: glows during the ROM boot log

// LED buttons (switch + LED), by silkscreen port (p1-p10).
constexpr darko::LedButton LED_BUTTON_1{BUTTON_1, LED_1};
constexpr darko::LedButton LED_BUTTON_2{BUTTON_2, LED_2};
constexpr darko::LedButton LED_BUTTON_3{BUTTON_3, LED_3};
constexpr darko::LedButton LED_BUTTON_4{BUTTON_4, LED_4};
constexpr darko::LedButton LED_BUTTON_5{BUTTON_5, LED_5};
constexpr darko::LedButton LED_BUTTON_6{BUTTON_6, LED_6};
constexpr darko::LedButton LED_BUTTON_7{BUTTON_7, LED_7};
constexpr darko::LedButton LED_BUTTON_8{BUTTON_8, LED_8};
constexpr darko::LedButton LED_BUTTON_9{BUTTON_9, LED_9};
constexpr darko::LedButton LED_BUTTON_10{BUTTON_10, LED_10};

// LED buttons by function. Change a function's port here; its actions are in buttonTable().
constexpr darko::Button PLAY_BUTTON = BUTTON_1;
constexpr darko::Led PLAY_LED = LED_1;
constexpr darko::LedButton PLAY_LED_BUTTON = LED_BUTTON_1;

constexpr darko::Button PAUSE_BUTTON = BUTTON_2;
constexpr darko::Led PAUSE_LED = LED_2;
constexpr darko::LedButton PAUSE_LED_BUTTON = LED_BUTTON_2;

constexpr darko::Button NEXT_BUTTON = BUTTON_3;
constexpr darko::Led NEXT_LED = LED_3;
constexpr darko::LedButton NEXT_LED_BUTTON = LED_BUTTON_3;

constexpr darko::Button PREVIOUS_BUTTON = BUTTON_4;
constexpr darko::Led PREVIOUS_LED = LED_4;
constexpr darko::LedButton PREVIOUS_LED_BUTTON = LED_BUTTON_4;

constexpr darko::Button SKIP_FORWARD_BUTTON = BUTTON_5;
constexpr darko::Led SKIP_FORWARD_LED = LED_5;
constexpr darko::LedButton SKIP_FORWARD_LED_BUTTON = LED_BUTTON_5;

constexpr darko::Button SKIP_BACKWARD_BUTTON = BUTTON_6;
constexpr darko::Led SKIP_BACKWARD_LED = LED_6;
constexpr darko::LedButton SKIP_BACKWARD_LED_BUTTON = LED_BUTTON_6;

constexpr darko::Button VOLUME_UP_BUTTON = BUTTON_7;
constexpr darko::Led VOLUME_UP_LED = LED_7;
constexpr darko::LedButton VOLUME_UP_LED_BUTTON = LED_BUTTON_7;

constexpr darko::Button VOLUME_DOWN_BUTTON = BUTTON_8;
constexpr darko::Led VOLUME_DOWN_LED = LED_8;
constexpr darko::LedButton VOLUME_DOWN_LED_BUTTON = LED_BUTTON_8;

constexpr darko::Button RANDOM_BUTTON = BUTTON_9;
constexpr darko::Led RANDOM_LED = LED_9;
constexpr darko::LedButton RANDOM_LED_BUTTON = LED_BUTTON_9;

constexpr darko::Button STOP_BUTTON = BUTTON_10;
constexpr darko::Led STOP_LED = LED_10;
constexpr darko::LedButton STOP_LED_BUTTON = LED_BUTTON_10;

// LED buttons by group (same groups as the console's button selectors).
constexpr darko::LedButton ALL_LED_BUTTONS[] = {LED_BUTTON_1, LED_BUTTON_2, LED_BUTTON_3, LED_BUTTON_4, LED_BUTTON_5,
                                                LED_BUTTON_6, LED_BUTTON_7, LED_BUTTON_8, LED_BUTTON_9, LED_BUTTON_10};
constexpr darko::LedButton PLAYBACK_LED_BUTTONS[] = {PLAY_LED_BUTTON, PAUSE_LED_BUTTON, STOP_LED_BUTTON};
constexpr darko::LedButton INTERTRACK_LED_BUTTONS[] = {NEXT_LED_BUTTON, PREVIOUS_LED_BUTTON, RANDOM_LED_BUTTON};
constexpr darko::LedButton INTRATRACK_LED_BUTTONS[] = {SKIP_FORWARD_LED_BUTTON, SKIP_BACKWARD_LED_BUTTON};
constexpr darko::LedButton NAVIGATION_LED_BUTTONS[] = {NEXT_LED_BUTTON, PREVIOUS_LED_BUTTON, RANDOM_LED_BUTTON,
                                                       SKIP_FORWARD_LED_BUTTON, SKIP_BACKWARD_LED_BUTTON};
constexpr darko::LedButton VOLUME_LED_BUTTONS[] = {VOLUME_UP_LED_BUTTON, VOLUME_DOWN_LED_BUTTON};

/* I2S audio: one bus to all outputs. Digital: two MAX98357A amps (U2 left or
 * mono, U5 right) drive speakers J3/J4. Analog: a PCM5102A DAC (U6) drives the
 * line outputs (J5 3.5 mm jack, J6 header), left and right. `output mono` sends
 * (L+R)/2 to every output; `output stereo` sends left and right. */
constexpr Gpio I2S_BCLK_GPIO = GPIO_4;
constexpr Gpio I2S_LRC_GPIO = GPIO_5;
constexpr Gpio I2S_DOUT_GPIO = GPIO_6;

// microSD breakout (SPI)
constexpr Gpio SD_CS_GPIO = GPIO_10;
constexpr Gpio SD_MOSI_GPIO = GPIO_11;
constexpr Gpio SD_SCK_GPIO = GPIO_12;
constexpr Gpio SD_MISO_GPIO = GPIO_13;
constexpr uint32_t SD_SPI_HZ = 20000000; // Hz

/* Status LEDs. D1 (red, PWR) runs from 3V3 and needs no GPIO. D2 (green,
 * STATUS) is on while the firmware runs and blinks for a while after an error
 * is logged. GPIO46 is a strapping pin; an LED to GND only pulls it low, which
 * is its normal boot level. */
constexpr Gpio STATUS_LED_GPIO = GPIO_46;
constexpr uint32_t STATUS_BLINK_MS = 250;  // ms, half period of the error blink
constexpr uint32_t STATUS_ERROR_MS = 3000; // ms, how long it blinks after an error

/* LED buttons, one 4-pin JST XH (2.50 mm) port each: switch, GND, LED+, LED-.
 * Switch pins use the internal pull-up (switch closes to GND). LED pins drive
 * each LED through a low-side MOSFET (see hardware/): LEDC PWM for the first 8,
 * the sigma-delta modulator for the rest (8 more channels).
 * p10 uses UART0 (GPIO43/44), which the DevKitC-1 build uses for the serial
 * console, so p10 is only in the table on the custom PCB (USB console).
 * Fields: LED button, label ("" = press action name),
 *   press action, hold action (None = same as press). */
constexpr bool HAS_BUTTONS = !DARKO_PERIPHERAL;

inline std::vector<darko::ButtonDef> buttonTable() {
    using darko::Action;

    if (!HAS_BUTTONS)
        return {};

    return {
        {PLAY_LED_BUTTON, "play", Action::Restart, Action::Stop},
        {PAUSE_LED_BUTTON, "", Action::TogglePause, Action::Stop},
        {NEXT_LED_BUTTON, "", Action::Next, Action::None},
        {PREVIOUS_LED_BUTTON, "", Action::Previous, Action::None},
        {SKIP_FORWARD_LED_BUTTON, "", Action::SkipForward, Action::None},
        {SKIP_BACKWARD_LED_BUTTON, "", Action::SkipBackward, Action::None},
        {VOLUME_UP_LED_BUTTON, "", Action::VolumeUp, Action::None},
        {VOLUME_DOWN_LED_BUTTON, "", Action::VolumeDown, Action::None},
        {RANDOM_LED_BUTTON, "", Action::Random, Action::None},
#if ARDUINO_USB_CDC_ON_BOOT
        {STOP_LED_BUTTON, "", Action::Stop, Action::None},
#endif
    };
}
constexpr uint32_t DEBOUNCE_MS = 30;     // ms
constexpr uint32_t LONG_PRESS_MS = 1000; // ms

// LED brightness: min, max, step, default. LEDs are on at boot.
constexpr float LED_MIN = 0;           // %
constexpr float LED_MAX = 100;         // %
constexpr float LED_STEP = 10;         // %
constexpr float LED_DEFAULT = 50;      // %
constexpr float LED_GAMMA = 2.2f;      // exponent, perceived-brightness correction
constexpr uint32_t LED_PWM_HZ = 5000;  // Hz
constexpr uint32_t LED_SD_HZ = 312500; // Hz, sigma-delta pulse rate (LEDs 9+)
constexpr uint32_t LED_REFRESH_MS = 5; // ms
constexpr uint8_t LED_PWM_BITS = 10;   // bits

// Output gain at 100 % volume (ESP8266Audio range 0.0-4.0; above 1.0 clips).
constexpr float MAX_GAIN = 1.0f; // x (linear gain)

/* Volume (%), speed (x) and skip amount (s): min, max, step, default.
 * All can be changed at run time from the serial console. */
constexpr float VOLUME_MIN = 0;       // %
constexpr float VOLUME_MAX = 100;     // %
constexpr float VOLUME_STEP = 5;      // %
constexpr float VOLUME_DEFAULT = 25;  // %
constexpr float SPEED_MIN = 0.5f;     // x (playback rate)
constexpr float SPEED_MAX = 2.0f;     // x
constexpr float SPEED_STEP = 0.1f;    // x
constexpr float SPEED_DEFAULT = 1.0f; // x
constexpr float SKIP_MIN = 1;         // s
constexpr float SKIP_MAX = 300;       // s
constexpr float SKIP_STEP = 5;        // s
constexpr float SKIP_DEFAULT = 10;    // s

// Start playing as soon as the board boots.
constexpr bool AUTOPLAY_ON_BOOT = false;

// Firmware image looked for in the SD card root at boot.
constexpr const char* FIRMWARE_FILE = "/firmware.bin";

/* Playlists: every .m3u file in the card root (one file name per line) is a
 * playlist. The player starts on this one if it exists, else on playlist 0
 * (every track). */
constexpr const char* START_PLAYLIST = "playlist";

// Optional per-track overrides for volume, speed and skip amount (see README).
constexpr const char* TRACK_SETTINGS_FILE = "/tracks.ini";

constexpr uint32_t SERIAL_BAUD = 115200; // baud

/* Peripheral: the BrightSign may not read the USB serial port (while it boots, or with no script).
 * Writes then drop instead of blocking playback, and the buffer holds a whole reply (help is
 * about 1.3 KB). */
constexpr bool SERIAL_NEVER_BLOCKS = DARKO_PERIPHERAL;
constexpr size_t SERIAL_TX_BUFFER = 4096; // bytes

} // namespace cfg
