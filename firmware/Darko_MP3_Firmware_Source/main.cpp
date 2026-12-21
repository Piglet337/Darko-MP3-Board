// main.cpp

/* Darko MP3 Board firmware
 *
 * Boot: mount microSD -> apply /firmware.bin if present -> load every *.wav
 * in the card root (playlist 0) and every *.m3u (playlists 1..), read track
 * lengths and /tracks.ini overrides; start on /playlist.m3u if present.
 * Buttons: N LED buttons (src/config.h); each runs its press action on a
 *   short press and its hold action after LONG_PRESS_MS. The Peripheral
 *   build (DARKO_PERIPHERAL) has none: a BrightSign sends console commands.
 * Serial console (115200): every playback, navigation, adjustment, button
 * LED and pattern command; type "help". */

#include <Arduino.h>
#include <SD.h>
#include <SPI.h>

#include <cmath>
#include <map>
#include <string>
#include <vector>

#include "audio_format.h"
#include "button_panel.h"
#include "commands.h"
#include "config.h"
#include "error_log.h"
#include "esp32_backend.h"
#include "library.h"
#include "player_controller.h"
#include "sd_update.h"

namespace {

uint32_t hardwareRandom(uint32_t bound) { return bound ? esp_random() % bound : 0; }

darko::PlayerSettings playerSettings() {
    darko::PlayerSettings s;
    s.volumeMin = cfg::VOLUME_MIN;
    s.volumeMax = cfg::VOLUME_MAX;
    s.volumeStep = cfg::VOLUME_STEP;
    s.volumeDefault = cfg::VOLUME_DEFAULT;
    s.speedMin = cfg::SPEED_MIN;
    s.speedMax = cfg::SPEED_MAX;
    s.speedStep = cfg::SPEED_STEP;
    s.speedDefault = cfg::SPEED_DEFAULT;
    s.skipMin = cfg::SKIP_MIN;
    s.skipMax = cfg::SKIP_MAX;
    s.skipStep = cfg::SKIP_STEP;
    s.skipDefault = cfg::SKIP_DEFAULT;

    return s;
}

darko::BrightnessSettings ledSettings() {
    darko::BrightnessSettings s;
    s.min = cfg::LED_MIN;
    s.max = cfg::LED_MAX;
    s.step = cfg::LED_STEP;
    s.defaultValue = cfg::LED_DEFAULT;

    return s;
}

Esp32SdBackend audio;
darko::Library library;
darko::PlayerController player(audio, library.at(0), hardwareRandom, playerSettings());
darko::ButtonPanel panel(
    cfg::buttonTable(), hardwareRandom, [] { return static_cast<uint32_t>(millis()); }, ledSettings(), cfg::DEBOUNCE_MS,
    cfg::LONG_PRESS_MS);
darko::CommandProcessor console(player, hardwareRandom, cfg::HAS_BUTTONS ? &panel : nullptr, &library);
darko::ErrorLog errorLog;
uint32_t loggedFailures = 0; // player failures already in errorLog

bool errorSeen = false;       // an error has been logged since boot
uint32_t lastErrorMs = 0;     // when the last one was logged
bool firmwareRunning = false; // setup() finished: STATUS LED on

void report(const darko::Error& e) { errorLog.record(e, millis()); }

// STATUS LED: off until setup() finishes, then on; blinks for STATUS_ERROR_MS after an error.
void refreshStatusLed() {
    const uint32_t now = millis();
    bool on = firmwareRunning;

    if (on && errorSeen && now - lastErrorMs < cfg::STATUS_ERROR_MS)
        on = (now / cfg::STATUS_BLINK_MS) % 2 == 0;

    digitalWrite(cfg::STATUS_LED_GPIO, on ? HIGH : LOW);
}

// How each button's LED is driven: LEDC PWM (first 8), sigma-delta (next 8) or not at all.
enum class LedDrive { None, Ledc, SigmaDelta };

struct LedOutput {
    LedDrive drive;
    int channel;
};

std::vector<LedOutput> ledOutput; // per button
uint32_t lastLedRefresh = 0;
bool sdMounted = false;
String consoleLine;

bool mountSd() {
    if (sdMounted)
        return true;

    sdMounted = SD.begin(cfg::SD_CS_GPIO, SPI, cfg::SD_SPI_HZ);

    if (!sdMounted) {
        report(darko::Error(darko::ErrorCode::SdMountFailed));
        SD.end();
    }

    return sdMounted;
}

bool endsWith(const std::string& s, const char* tail) {
    const size_t n = strlen(tail);

    if (s.size() < n)
        return false;

    for (size_t i = 0; i < n; i++)
        if (tolower(s[s.size() - n + i]) != tail[i])
            return false;

    return true;
}

std::string readText(const char* path) {
    File f = SD.open(path);

    if (!f || f.isDirectory())
        return "";

    return f.readString().c_str();
}

// Length of a WAV file from its header, in ms; 0 if it can't be read.
uint32_t wavLengthMs(const std::string& name) {
    File f = SD.open(("/" + name).c_str());

    if (!f)
        return 0;

    std::vector<uint8_t> head(4096);
    const size_t n = f.read(head.data(), head.size());
    darko::PcmFormat fmt;
    darko::Error err; // reported when the track is played

    if (!darko::parseWavHeader(head.data(), n, fmt, err))
        return 0;

    const uint32_t available = f.size() > fmt.dataOffset ? f.size() - fmt.dataOffset : 0;

    if (fmt.dataBytes == 0 || fmt.dataBytes > available)
        fmt.dataBytes = available;

    return darko::pcmDurationMs(fmt);
}

/* (Re)reads the card root: tracks, .m3u playlists, track lengths and
 * tracks.ini. Stays on the same playlist (by name) if it still exists. */
void scanCard() {
    const std::string current = player.playlist().name();

    player.stop();

    if (sdMounted) {
        SD.end();

        sdMounted = false;
    }
    if (!mountSd()) {
        library.load({}, {});
        player.setPlaylist(library.at(0));

        return;
    }

    std::vector<std::string> names;
    std::map<std::string, std::string> m3u;
    File root = SD.open("/");

    for (File f = root.openNextFile(); f; f = root.openNextFile()) {
        if (f.isDirectory())
            continue;

        const std::string name = f.name();

        names.push_back(name);

        if (endsWith(name, ".m3u"))
            m3u[name] = f.readString().c_str();
    }

    library.load(names, m3u);

    const std::string ini = readText(cfg::TRACK_SETTINGS_FILE);

    if (!ini.empty()) {
        darko::TrackSettingsMap settings;
        std::vector<darko::Error> errors;

        darko::parseTrackSettings(ini, settings, errors);

        for (const darko::Error& e : errors)
            report(e.withDetail(cfg::TRACK_SETTINGS_FILE + 1));

        library.setTrackSettings(settings);
    }
    for (size_t i = 0; i < library.at(0).size(); i++) {
        const std::string& name = library.at(0).at(i);

        library.setTrackLength(name, wavLengthMs(name));
    }

    static bool firstScan = true; // boot: start on START_PLAYLIST; rescan: stay where we were
    int id = library.find(firstScan ? cfg::START_PLAYLIST : current.c_str());

    if (id < 0 && !firstScan)
        id = library.find(cfg::START_PLAYLIST);

    firstScan = false;

    player.setPlaylist(library.at(id < 0 ? 0 : static_cast<size_t>(id)));
    Serial.printf("[sd] %u track(s), %u playlist(s); playlist %d %s\n", (unsigned)library.at(0).size(),
                  (unsigned)library.size(), player.playlist().id(), player.playlist().name().c_str());
}

void setupButtons() {
    const int ledcChannels = 8;  // ESP32-S3 LEDC
    const int sigmaChannels = 8; // ESP32-S3 sigma-delta modulator
    int nextLedc = 0;
    int nextSigma = 0;

    for (const darko::ButtonDef& b : panel.buttons) {
        pinMode(b.switchGpio, INPUT_PULLUP); // switch closes to GND

        LedOutput out = {LedDrive::None, -1};

        if (b.ledGpio >= 0 && nextLedc < ledcChannels) {
            out = {LedDrive::Ledc, nextLedc++};

            ledcSetup(out.channel, cfg::LED_PWM_HZ, cfg::LED_PWM_BITS);
            ledcAttachPin(b.ledGpio, out.channel);
        } else if (b.ledGpio >= 0 && nextSigma < sigmaChannels) {
            out = {LedDrive::SigmaDelta, nextSigma++};

            sigmaDeltaSetup(b.ledGpio, out.channel, cfg::LED_SD_HZ);
            sigmaDeltaWrite(out.channel, 0);
        } else if (b.ledGpio >= 0) {
            report(darko::Error(darko::ErrorCode::NoLedChannel, "port " + std::to_string(b.port)));
        }

        ledOutput.push_back(out);
    }

    std::vector<size_t> all;

    for (size_t i = 0; i < panel.buttons.size(); i++)
        all.push_back(i);

    panel.leds.on(all);
}

void runAction(darko::Action a, const darko::ButtonDef& b) {
    if (library.at(0).empty())
        scanCard(); // card may have been inserted after boot

    const bool ok = darko::performAction(a, player);

    Serial.printf("[button] p%d %s%s\n", b.port, darko::actionName(a), ok ? "" : " (nothing to do)");
}

/* Press, hold and release are detected (and logged) for every button. The
 * hold action runs when the hold starts; the press action on a release that
 * came before the hold time. */
void pollButtons() {
    for (size_t i = 0; i < panel.buttons.size(); i++) {
        const darko::ButtonDef& b = panel.buttons[i];
        const darko::ButtonEvent e = panel.feed(i, digitalRead(b.switchGpio) == LOW);

        if (e.type == darko::ButtonEventType::None)
            continue;

        if (e.type == darko::ButtonEventType::Release)
            Serial.printf("[button] p%d release after %u ms%s\n", b.port, (unsigned)e.heldMs,
                          e.wasHeld ? " (held)" : "");
        else
            Serial.printf("[button] p%d %s\n", b.port, darko::buttonEventName(e.type));

        const darko::Action a = darko::actionForEvent(b, e);

        if (a != darko::Action::None)
            runAction(a, b);
    }
}

void refreshLeds() {
    const uint32_t now = millis();

    if (now - lastLedRefresh < cfg::LED_REFRESH_MS)
        return;

    lastLedRefresh = now;
    const uint32_t full = (1u << cfg::LED_PWM_BITS) - 1;

    for (size_t i = 0; i < ledOutput.size(); i++) {
        const LedOutput& out = ledOutput[i];

        if (out.drive == LedDrive::None)
            continue;

        const float duty = std::pow(panel.leds.level(i, now) / 100.0f, cfg::LED_GAMMA);

        if (out.drive == LedDrive::Ledc)
            ledcWrite(out.channel, static_cast<uint32_t>(duty * full + 0.5f));
        else
            sigmaDeltaWrite(out.channel, static_cast<uint8_t>(duty * 255 + 0.5f));
    }
}

void handleConsole() {
    while (Serial.available()) {
        const char c = static_cast<char>(Serial.read());

        if (c != '\n' && c != '\r') {
            if (consoleLine.length() < 200)
                consoleLine += c;

            continue;
        }

        if (consoleLine.isEmpty())
            continue;

        consoleLine.trim();

        if (consoleLine.equalsIgnoreCase("rescan")) {
            scanCard();
            Serial.printf("ok: %u track(s)\n", (unsigned)library.at(0).size());
        } else {
            Serial.println(console.execute(consoleLine.c_str()).c_str());
        }

        consoleLine = "";
    }
}

void setupSerial() {
#if ARDUINO_USB_CDC_ON_BOOT
    if (cfg::SERIAL_NEVER_BLOCKS) {
        Serial.setTxBufferSize(cfg::SERIAL_TX_BUFFER);
        Serial.setTxTimeoutMs(0);
    }
#endif

    Serial.begin(cfg::SERIAL_BAUD);
    delay(200);
}

} // namespace

void setup() {
    pinMode(cfg::STATUS_LED_GPIO, OUTPUT);
    digitalWrite(cfg::STATUS_LED_GPIO, LOW);
    setupSerial();
    Serial.printf("\n%s firmware %s (type 'help')\n",
                  cfg::HAS_BUTTONS ? "Darko MP3 Board" : "Darko MP3 Board Peripheral", FW_VERSION);
    errorLog.setHandler([](const darko::LoggedError& e) {
        Serial.printf("[error] %s (%s)\n", e.error.describe().c_str(), darko::errorAreaName(e.error.area()));
        errorSeen = true;
        lastErrorMs = millis();
    });
    console.setErrorLog(&errorLog);
    console.setVersion(FW_VERSION);

    setupButtons();
    SPI.begin(cfg::SD_SCK_GPIO, cfg::SD_MISO_GPIO, cfg::SD_MOSI_GPIO, cfg::SD_CS_GPIO);

    darko::Error updateError;
    const sdupdate::Result update =
        mountSd() ? sdupdate::applyFromSd(SD, cfg::FIRMWARE_FILE, updateError) : sdupdate::Result::NoFile;

    report(updateError);

    if (update == sdupdate::Result::Updated) {
        SD.end();
        Serial.println("[update] rebooting into new firmware");
        delay(100);
        ESP.restart();
    }

    report(audio.begin(cfg::I2S_BCLK_GPIO, cfg::I2S_LRC_GPIO, cfg::I2S_DOUT_GPIO, cfg::MAX_GAIN));
    scanCard();
    player.adjust(darko::Setting::Volume, darko::Adjust::Reset); // push initial gain

    if (cfg::AUTOPLAY_ON_BOOT)
        player.start();

    firmwareRunning = true;
    refreshStatusLed();
}

// Tracks the player couldn't open (from buttons, the console or end-of-track) go to the error log.
void logPlayerFailures() {
    if (player.failureCount() == loggedFailures)
        return;

    loggedFailures = player.failureCount();

    report(player.lastError());
}

void loop() {
    player.update();
    logPlayerFailures();
    pollButtons();
    refreshLeds();
    refreshStatusLed();
    handleConsole();
}
