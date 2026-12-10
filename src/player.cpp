#include "player.h"

#include <AudioFileSourceSD.h>
#include <AudioGeneratorMP3.h>
#include <AudioOutputI2S.h>

void Mp3Player::begin(int bclk, int lrc, int dout, float gain) {
  out_ = new AudioOutputI2S(0, AudioOutputI2S::EXTERNAL_I2S);
  out_->SetPinout(bclk, lrc, dout);
  out_->SetGain(gain);
}

bool Mp3Player::play() {
  release();
  if (!hasTrack()) return false;

  file_ = new AudioFileSourceSD(path_.c_str());
  if (!file_->isOpen()) {
    Serial.printf("[player] cannot open %s\n", path_.c_str());
    release();
    return false;
  }

  mp3_ = new AudioGeneratorMP3();
  if (!mp3_->begin(file_, out_)) {
    Serial.printf("[player] cannot decode %s\n", path_.c_str());
    release();
    return false;
  }
  Serial.printf("[player] playing %s\n", path_.c_str());
  return true;
}

void Mp3Player::stop() {
  if (isPlaying()) Serial.println("[player] stopped");
  release();
}

bool Mp3Player::isPlaying() const { return mp3_ && mp3_->isRunning(); }

void Mp3Player::loop() {
  if (isPlaying() && !mp3_->loop()) {
    Serial.println("[player] finished");
    release();
  }
}

void Mp3Player::release() {
  if (mp3_) {
    if (mp3_->isRunning()) mp3_->stop();
    delete mp3_;
    mp3_ = nullptr;
  }
  if (file_) {
    file_->close();
    delete file_;
    file_ = nullptr;
  }
}

String findFirstMp3(fs::FS& fs) {
  String best;
  File root = fs.open("/");
  if (!root || !root.isDirectory()) return best;

  for (File f = root.openNextFile(); f; f = root.openNextFile()) {
    if (f.isDirectory()) continue;
    String name = f.name();  // basename on Arduino-ESP32 2.x
    int slash = name.lastIndexOf('/');
    if (slash >= 0) name = name.substring(slash + 1);
    // Skip hidden files, including macOS "._song.mp3" resource forks.
    if (name.startsWith(".")) continue;
    String lower = name;
    lower.toLowerCase();
    if (!lower.endsWith(".mp3")) continue;
    if (best.isEmpty() || name.compareTo(best) < 0) best = name;
  }
  return best.isEmpty() ? best : "/" + best;
}
