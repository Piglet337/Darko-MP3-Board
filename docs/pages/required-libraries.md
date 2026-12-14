# Darko MP3 Board: required libraries

PlatformIO installs these automatically from `firmware/platformio.ini` on the first build; nothing is installed by hand.

| Library | Version | Purpose |
|---|---|---|
| Arduino-ESP32 core (via `espressif32` platform) | 6.9.0 / core 2.0.17 | SD, SPI, Update (OTA), I2S driver, LEDC PWM. No other libraries are needed. |
