#pragma once

#include <Arduino.h>

#ifndef FW_VERSION
#define FW_VERSION "dev"
#endif

// Pin choices avoid ESP32-S3 strapping pins (0, 3, 45, 46), USB (19, 20)
// and the octal-PSRAM pins (35-37) used on N8R8/N16R8 modules.
namespace cfg {

// MAX98357A I2S amplifier
constexpr int PIN_I2S_BCLK = 4;
constexpr int PIN_I2S_LRC = 5;
constexpr int PIN_I2S_DOUT = 6;

// microSD breakout (SPI)
constexpr int PIN_SD_CS = 10;
constexpr int PIN_SD_MOSI = 11;
constexpr int PIN_SD_SCK = 12;
constexpr int PIN_SD_MISO = 13;
constexpr uint32_t SD_SPI_HZ = 20000000;

// Momentary push button between this pin and GND (internal pull-up used)
constexpr int PIN_BUTTON = 7;
constexpr uint32_t DEBOUNCE_MS = 30;
constexpr uint32_t LONG_PRESS_MS = 1000;

// Output gain (ESP8266Audio range 0.0-4.0). Keep low for small speakers.
constexpr float VOLUME = 0.25f;

// Start playing as soon as the board boots.
constexpr bool AUTOPLAY_ON_BOOT = false;

// Firmware image looked for in the SD card root at boot.
constexpr const char* FIRMWARE_FILE = "/firmware.bin";

}  // namespace cfg
