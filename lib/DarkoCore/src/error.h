// error.h

/* Error definitions for the whole board: every error code, its area, severity and text, and the Error
 * object passed around when something goes wrong. Add a new error here and in errorTable() (error.cpp). */

#pragma once

#include <cstdint>
#include <string>
#include <vector>

namespace darko {

// Where an error comes from; the hundreds digit of its code.
enum class ErrorArea : uint8_t {
    None = 0,
    SdCard = 1,
    Audio = 2,
    Settings = 3,
    Leds = 4,
    Update = 5,
};

enum class ErrorSeverity : uint8_t {
    Warning, // something was skipped; the board keeps working
    Error,   // a feature doesn't work until it is fixed
};

// Error codes, shown as "E<code>". Codes never change meaning; retired codes aren't reused.
enum class ErrorCode : uint16_t {
    None = 0,

    // 1xx microSD card
    SdMountFailed = 101,
    SdReadOnly = 102,
    FileOpenFailed = 103,

    // 2xx audio
    NotWav = 201,
    CompressedWav = 202,
    UnsupportedWav = 203,
    DamagedWavHeader = 204,
    AudioDriverFailed = 205,

    // 3xx settings files (tracks.ini)
    SettingsSyntax = 301,
    SettingBeforeTrack = 302,
    UnknownSetting = 303,
    SettingNotNumber = 304,

    // 4xx LEDs
    NoLedChannel = 401,

    // 5xx firmware update from the card
    UpdateEmptyImage = 501,
    UpdateBeginFailed = 502,
    UpdateShortWrite = 503,
    UpdateInvalidImage = 504,
};

// The definition of one error code.
struct ErrorInfo {
    const char* name; // enum name, e.g. "SdMountFailed"
    const char* text; // what went wrong, for people
    ErrorCode code;
    ErrorArea area;
    ErrorSeverity severity;
};

const std::vector<ErrorInfo>& errorTable();
const ErrorInfo& errorInfo(ErrorCode code); // the None entry for unknown codes
const char* errorAreaName(ErrorArea area);

/* An error code plus details (file name, line number, ...). A default
 * Error means "no error": ok() is true and it converts to false. */
class Error {
public:
    Error() = default;
    explicit Error(ErrorCode code, std::string detail = "");

    ErrorCode code() const { return code_; }
    const std::string& detail() const { return detail_; }
    bool ok() const { return code_ == ErrorCode::None; }
    explicit operator bool() const { return !ok(); } // true if there is an error

    ErrorArea area() const { return errorInfo(code_).area; }
    ErrorSeverity severity() const { return errorInfo(code_).severity; }
    const char* text() const { return errorInfo(code_).text; }

    std::string message() const;  // "unsupported WAV format: a.wav"
    std::string describe() const; // "E203 unsupported WAV format: a.wav", or "ok"

    // Same error with context in front of the detail: "song.wav (format 0x0055)".
    Error withDetail(const std::string& context) const;

private:
    std::string detail_;
    ErrorCode code_ = ErrorCode::None;
};

} // namespace darko
