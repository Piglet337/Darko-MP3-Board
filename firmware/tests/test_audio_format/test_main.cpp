// test_main.cpp

// WAV file names, headers, sample conversion and timing.

#include <unity.h>

#include <string>
#include <vector>

#include "audio_format.h"

using namespace darko;
using Bytes = std::vector<uint8_t>;

void setUp() {}
void tearDown() {}

static void le16(Bytes& b, uint16_t v) {
    b.push_back(v & 0xFF);
    b.push_back(v >> 8);
}
static void le32(Bytes& b, uint32_t v) {
    for (int i = 0; i < 4; i++)
        b.push_back((v >> (8 * i)) & 0xFF);
}
static void tag(Bytes& b, const char* t) { b.insert(b.end(), t, t + 4); }

static Bytes wav(uint16_t fmtTag, uint16_t ch, uint32_t rate, uint16_t bits, uint32_t dataBytes, bool listChunk) {
    Bytes b;

    tag(b, "RIFF");
    le32(b, 0);
    tag(b, "WAVE");

    if (listChunk) {
        tag(b, "LIST");
        le32(b, 6);
        b.insert(b.end(), 6, 'x');
    }

    tag(b, "fmt ");
    le32(b, 16);
    le16(b, fmtTag);
    le16(b, ch);
    le32(b, rate);
    le32(b, rate * ch * bits / 8);
    le16(b, ch * bits / 8);
    le16(b, bits);
    tag(b, "data");
    le32(b, dataBytes);

    return b;
}

static void only_visible_wav_files_are_audio() {
    for (const char* n : {"a.wav", "B.WAV", "c.Wave", "dir/d.wav"})
        TEST_ASSERT_TRUE_MESSAGE(isAudioName(n), n);
    for (const char* n : {"a.mp3", "a.ogg", "a.aiff", "a.raw", "a.flac", "._a.wav", ".hidden.wav", "wav", "notes.txt"})
        TEST_ASSERT_FALSE_MESSAGE(isAudioName(n), n);
}

static void parses_wav_pcm_header() {
    Bytes b = wav(1, 2, 44100, 16, 1000, false);
    PcmFormat f;
    Error err;

    TEST_ASSERT_TRUE(parseWavHeader(b.data(), b.size(), f, err));
    TEST_ASSERT_EQUAL_UINT32(44100, f.sampleRate);
    TEST_ASSERT_EQUAL(2, f.channels);
    TEST_ASSERT_EQUAL(16, f.bits);
    TEST_ASSERT_EQUAL_UINT32(44, f.dataOffset);
    TEST_ASSERT_EQUAL_UINT32(1000, f.dataBytes);
}

static void skips_extra_chunks() {
    Bytes b = wav(1, 1, 22050, 8, 500, true);
    PcmFormat f;
    Error err;

    TEST_ASSERT_TRUE(parseWavHeader(b.data(), b.size(), f, err));
    TEST_ASSERT_EQUAL_UINT32(44 + 14, f.dataOffset);
    TEST_ASSERT_EQUAL(8, f.bits);
}

static void explains_what_it_cannot_play() {
    PcmFormat f;
    Error err;
    Bytes mp3InWav = wav(0x55, 2, 44100, 16, 1000, false);

    TEST_ASSERT_FALSE(parseWavHeader(mp3InWav.data(), mp3InWav.size(), f, err));
    TEST_ASSERT_EQUAL_STRING("E202 compressed WAV; save it as PCM: format 0x0055", err.describe().c_str());

    Bytes odd = wav(1, 2, 44100, 12, 1000, false);

    TEST_ASSERT_FALSE(parseWavHeader(odd.data(), odd.size(), f, err));
    TEST_ASSERT_EQUAL_STRING("E203 unsupported WAV format: 12-bit, 2 ch", err.describe().c_str());

    Bytes notWav(64, 0);

    TEST_ASSERT_FALSE(parseWavHeader(notWav.data(), notWav.size(), f, err));
    TEST_ASSERT_EQUAL(ErrorCode::NotWav, err.code());

    Bytes cut = wav(1, 2, 44100, 16, 1000, false);

    cut.resize(30);
    TEST_ASSERT_FALSE(parseWavHeader(cut.data(), cut.size(), f, err));
    TEST_ASSERT_EQUAL(ErrorCode::DamagedWavHeader, err.code());
}

static void converts_samples_to_16_bit() {
    PcmFormat f;
    f.channels = 2;
    int16_t out[2];
    f.bits = 8;
    const uint8_t u8[] = {0x80, 0xFF};

    pcmFrameToS16(u8, f, out);
    TEST_ASSERT_EQUAL_INT16(0, out[0]);
    TEST_ASSERT_EQUAL_INT16(127 << 8, out[1]);

    f.bits = 16;
    const uint8_t s16[] = {0x34, 0x12, 0xFF, 0xFF};

    pcmFrameToS16(s16, f, out);
    TEST_ASSERT_EQUAL_INT16(0x1234, out[0]);
    TEST_ASSERT_EQUAL_INT16(-1, out[1]);

    f.bits = 24;
    const uint8_t s24[] = {0xAA, 0x34, 0x12, 0x00, 0x00, 0x80};

    pcmFrameToS16(s24, f, out);
    TEST_ASSERT_EQUAL_INT16(0x1234, out[0]);
    TEST_ASSERT_EQUAL_INT16(-32768, out[1]);

    f.bits = 32;
    const uint8_t s32[] = {0x78, 0x56, 0x34, 0x12, 0x00, 0x00, 0xFF, 0xFF};

    pcmFrameToS16(s32, f, out);
    TEST_ASSERT_EQUAL_INT16(0x1234, out[0]);
    TEST_ASSERT_EQUAL_INT16(-1, out[1]);
}

static void time_math() {
    PcmFormat f;
    f.sampleRate = 44100;
    f.channels = 2;
    f.bits = 16;
    f.dataOffset = 44;
    f.dataBytes = 176400 * 3;

    TEST_ASSERT_EQUAL_UINT32(4, f.frameBytes());
    TEST_ASSERT_EQUAL_UINT32(3000, pcmDurationMs(f));
    TEST_ASSERT_EQUAL_UINT32(44 + 176400, pcmByteOffsetForMs(f, 1000));
    TEST_ASSERT_EQUAL_UINT32(44 + 4 * 441, pcmByteOffsetForMs(f, 10));
    TEST_ASSERT_EQUAL_UINT32(44 + 176400 * 3, pcmByteOffsetForMs(f, 9000)); // clamped to the end
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(only_visible_wav_files_are_audio);
    RUN_TEST(parses_wav_pcm_header);
    RUN_TEST(skips_extra_chunks);
    RUN_TEST(explains_what_it_cannot_play);
    RUN_TEST(converts_samples_to_16_bit);
    RUN_TEST(time_math);

    return UNITY_END();
}
