#pragma once

#include <Arduino.h>
#include <FS.h>

class AudioOutputI2S;
class AudioFileSourceSD;
class AudioGeneratorMP3;

// Plays a single MP3 file from the SD card through an I2S amplifier.
class Mp3Player {
 public:
  void begin(int bclk, int lrc, int dout, float gain);
  void setTrack(const String& path) { path_ = path; }
  bool hasTrack() const { return path_.length() > 0; }
  const String& track() const { return path_; }

  bool play();  // (re)starts the track from the beginning
  void stop();
  bool isPlaying() const;
  void loop();  // call as often as possible

 private:
  void release();

  String path_;
  AudioOutputI2S* out_ = nullptr;
  AudioFileSourceSD* file_ = nullptr;
  AudioGeneratorMP3* mp3_ = nullptr;
};

// Returns the alphabetically first *.mp3 in the root of fs ("" if none).
String findFirstMp3(fs::FS& fs);
