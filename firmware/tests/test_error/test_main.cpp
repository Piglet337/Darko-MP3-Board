// test_main.cpp

// Error codes and their definitions, the Error object, and the error log.

#include <unity.h>

#include <set>

#include "error.h"
#include "error_log.h"

using namespace darko;

void setUp() {}
void tearDown() {}

static void no_error_is_ok() {
    Error e;

    TEST_ASSERT_TRUE(e.ok());
    TEST_ASSERT_FALSE(static_cast<bool>(e));
    TEST_ASSERT_EQUAL(ErrorCode::None, e.code());
    TEST_ASSERT_EQUAL_STRING("ok", e.describe().c_str());
}

static void error_has_code_text_and_detail() {
    Error e(ErrorCode::UnsupportedWav, "a.wav");

    TEST_ASSERT_FALSE(e.ok());
    TEST_ASSERT_TRUE(static_cast<bool>(e));
    TEST_ASSERT_EQUAL(203, static_cast<int>(e.code()));
    TEST_ASSERT_EQUAL(ErrorArea::Audio, e.area());
    TEST_ASSERT_EQUAL(ErrorSeverity::Warning, e.severity());
    TEST_ASSERT_EQUAL_STRING("unsupported WAV format", e.text());
    TEST_ASSERT_EQUAL_STRING("unsupported WAV format: a.wav", e.message().c_str());
    TEST_ASSERT_EQUAL_STRING("E203 unsupported WAV format: a.wav", e.describe().c_str());
    TEST_ASSERT_EQUAL_STRING("E203 unsupported WAV format", Error(ErrorCode::UnsupportedWav).describe().c_str());
}

static void with_detail_adds_context() {
    const Error inner(ErrorCode::CompressedWav, "format 0x0055");
    const Error outer = inner.withDetail("song.wav");

    TEST_ASSERT_EQUAL(ErrorCode::CompressedWav, outer.code());
    TEST_ASSERT_EQUAL_STRING("song.wav (format 0x0055)", outer.detail().c_str());
    TEST_ASSERT_EQUAL_STRING("song.wav", Error(ErrorCode::NotWav).withDetail("song.wav").detail().c_str());
}

static void every_code_has_a_definition() {
    std::set<int> seen;

    for (const ErrorInfo& info : errorTable()) {
        TEST_ASSERT_TRUE(seen.insert(static_cast<int>(info.code)).second); // unique
        TEST_ASSERT_TRUE(info.text[0] != '\0');
        TEST_ASSERT_TRUE(info.name[0] != '\0');
        TEST_ASSERT_EQUAL(static_cast<int>(info.code) / 100, static_cast<int>(info.area)); // area = hundreds digit
        TEST_ASSERT_EQUAL_PTR(&info, &errorInfo(info.code));
    }

    TEST_ASSERT_TRUE(seen.count(0));
    TEST_ASSERT_EQUAL_STRING("SdMountFailed", errorInfo(ErrorCode::SdMountFailed).name);
    TEST_ASSERT_EQUAL_STRING("audio", errorAreaName(ErrorArea::Audio));
}

static void log_keeps_recent_errors_and_counts_all() {
    ErrorLog log(2);

    TEST_ASSERT_EQUAL(0, log.total());
    log.record(Error(ErrorCode::NotWav, "a.wav"), 100);
    log.record(Error(ErrorCode::UnsupportedWav, "b.wav"), 200);
    log.record(Error(ErrorCode::SdMountFailed), 300);
    log.record(Error(), 400); // no error: ignored
    TEST_ASSERT_EQUAL(3, log.total());
    TEST_ASSERT_EQUAL(2, log.recent().size()); // oldest dropped
    TEST_ASSERT_EQUAL(ErrorCode::UnsupportedWav, log.recent()[0].error.code());
    TEST_ASSERT_EQUAL(300, log.recent()[1].atMs);
    TEST_ASSERT_EQUAL(ErrorCode::SdMountFailed, log.last().code());
    log.clear();
    TEST_ASSERT_EQUAL(0, log.total());
    TEST_ASSERT_TRUE(log.recent().empty());
    TEST_ASSERT_TRUE(log.last().ok());
}

static void log_calls_its_handler() {
    ErrorLog log;
    std::string seen;

    log.setHandler([&](const LoggedError& e) { seen = e.error.describe(); });
    log.record(Error(ErrorCode::NoLedChannel, "port 9"), 5);
    TEST_ASSERT_EQUAL_STRING("E401 no LED PWM channel left: port 9", seen.c_str());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(no_error_is_ok);
    RUN_TEST(error_has_code_text_and_detail);
    RUN_TEST(with_detail_adds_context);
    RUN_TEST(every_code_has_a_definition);
    RUN_TEST(log_keeps_recent_errors_and_counts_all);
    RUN_TEST(log_calls_its_handler);

    return UNITY_END();
}
