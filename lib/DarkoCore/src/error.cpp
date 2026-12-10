// error.cpp

// The error table (code, area, severity, text) and Error formatting.

#include "error.h"

namespace darko {

const std::vector<ErrorInfo>& errorTable() {
    using A = ErrorArea;
    using C = ErrorCode;
    using S = ErrorSeverity;
    static const std::vector<ErrorInfo> table = {
        {"None", "no error", C::None, A::None, S::Warning},
        {"SdMountFailed", "no microSD card, or it can't be read", C::SdMountFailed, A::SdCard, S::Error},
        {"SdReadOnly", "microSD card is read-only", C::SdReadOnly, A::SdCard, S::Error},
        {"FileOpenFailed", "cannot open file", C::FileOpenFailed, A::SdCard, S::Warning},
        {"NotWav", "not a WAV file", C::NotWav, A::Audio, S::Warning},
        {"CompressedWav", "compressed WAV; save it as PCM", C::CompressedWav, A::Audio, S::Warning},
        {"UnsupportedWav", "unsupported WAV format", C::UnsupportedWav, A::Audio, S::Warning},
        {"DamagedWavHeader", "damaged WAV header", C::DamagedWavHeader, A::Audio, S::Warning},
        {"AudioDriverFailed", "I2S audio driver failed to start", C::AudioDriverFailed, A::Audio, S::Error},
        {"SettingsSyntax", "expected [track name] or setting = value", C::SettingsSyntax, A::Settings, S::Warning},
        {"SettingBeforeTrack", "setting before any [track name]", C::SettingBeforeTrack, A::Settings, S::Warning},
        {"UnknownSetting", "unknown setting", C::UnknownSetting, A::Settings, S::Warning},
        {"SettingNotNumber", "setting needs a number", C::SettingNotNumber, A::Settings, S::Warning},
        {"NoLedChannel", "no LED PWM channel left", C::NoLedChannel, A::Leds, S::Warning},
        {"UpdateEmptyImage", "firmware image is empty", C::UpdateEmptyImage, A::Update, S::Error},
        {"UpdateBeginFailed", "cannot start firmware update", C::UpdateBeginFailed, A::Update, S::Error},
        {"UpdateShortWrite", "firmware image was not completely written", C::UpdateShortWrite, A::Update, S::Error},
        {"UpdateInvalidImage", "firmware image is invalid", C::UpdateInvalidImage, A::Update, S::Error},
    };

    return table;
}

const ErrorInfo& errorInfo(ErrorCode code) {
    for (const ErrorInfo& info : errorTable())
        if (info.code == code)
            return info;

    return errorTable().front();
}

const char* errorAreaName(ErrorArea area) {
    switch (area) {
    case ErrorArea::SdCard:
        return "sd";
    case ErrorArea::Audio:
        return "audio";
    case ErrorArea::Settings:
        return "settings";
    case ErrorArea::Leds:
        return "leds";
    case ErrorArea::Update:
        return "update";
    default:
        return "none";
    }
}

Error::Error(ErrorCode code, std::string detail) : detail_(std::move(detail)), code_(code) {}

std::string Error::message() const { return detail_.empty() ? text() : std::string(text()) + ": " + detail_; }

std::string Error::describe() const {
    if (ok())
        return "ok";

    return "E" + std::to_string(static_cast<int>(code_)) + " " + message();
}

Error Error::withDetail(const std::string& context) const {
    return Error(code_, detail_.empty() ? context : context + " (" + detail_ + ")");
}

} // namespace darko
