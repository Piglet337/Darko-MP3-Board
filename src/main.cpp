// Darko MP3 Board firmware
//
// Boot: mount microSD -> apply /firmware.bin if present -> find first *.mp3.
// Button: short press = play from the beginning (restart)
//         long press  = stop

#include <Arduino.h>
#include <SD.h>
#include <SPI.h>

#include "button.h"
#include "config.h"
#include "player.h"
#include "sd_update.h"

namespace {

Button button(cfg::PIN_BUTTON, cfg::DEBOUNCE_MS, cfg::LONG_PRESS_MS);
Mp3Player player;
bool sdMounted = false;

bool mountSd() {
  if (sdMounted) return true;
  sdMounted = SD.begin(cfg::PIN_SD_CS, SPI, cfg::SD_SPI_HZ);
  if (!sdMounted) {
    Serial.println("[sd] no card / mount failed");
    SD.end();
  }
  return sdMounted;
}

// Finds a track, remounting the card if needed (e.g. inserted after boot).
bool ensureTrack() {
  if (player.hasTrack()) return true;
  if (!mountSd()) return false;
  const String track = findFirstMp3(SD);
  if (track.isEmpty()) {
    Serial.println("[sd] no .mp3 file in card root");
    SD.end();
    sdMounted = false;  // remount next time so a re-inserted card is seen
    return false;
  }
  Serial.printf("[sd] track: %s\n", track.c_str());
  player.setTrack(track);
  return true;
}

}  // namespace

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.printf("\nDarko MP3 Board firmware %s\n", FW_VERSION);

  button.begin();
  SPI.begin(cfg::PIN_SD_SCK, cfg::PIN_SD_MISO, cfg::PIN_SD_MOSI, cfg::PIN_SD_CS);

  if (mountSd() &&
      sdupdate::applyFromSd(SD, cfg::FIRMWARE_FILE) == sdupdate::Result::Updated) {
    SD.end();
    Serial.println("[update] rebooting into new firmware");
    delay(100);
    ESP.restart();
  }

  player.begin(cfg::PIN_I2S_BCLK, cfg::PIN_I2S_LRC, cfg::PIN_I2S_DOUT, cfg::VOLUME);

  if (ensureTrack() && cfg::AUTOPLAY_ON_BOOT) player.play();
}

void loop() {
  player.loop();

  switch (button.poll(millis())) {
    case Button::Event::ShortPress:
      if (ensureTrack() && !player.play()) {
        // File vanished (card swapped?) - forget it and rescan next press.
        player.setTrack("");
        SD.end();
        sdMounted = false;
      }
      break;
    case Button::Event::LongPress:
      player.stop();
      break;
    case Button::Event::None:
      break;
  }
}
