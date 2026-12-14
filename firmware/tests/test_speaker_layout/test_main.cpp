// test_main.cpp

// Mono/stereo output and the mixer that fits any source onto it.

#include <unity.h>

#include "speaker_layout.h"

using namespace darko;

void setUp() {}
void tearDown() {}

static void parse_and_name_layouts() {
    Layout l;

    TEST_ASSERT_TRUE(parseLayout("mono", l));
    TEST_ASSERT_EQUAL(Layout::Mono, l);
    TEST_ASSERT_TRUE(parseLayout("stereo", l));
    TEST_ASSERT_EQUAL(Layout::Stereo, l);
    TEST_ASSERT_FALSE(parseLayout("5.1", l));
    TEST_ASSERT_EQUAL(1, layoutChannels(Layout::Mono));
    TEST_ASSERT_EQUAL(2, layoutChannels(Layout::Stereo));
    TEST_ASSERT_EQUAL_STRING("stereo", layoutName(Layout::Stereo));
}

static void stereo_source_on_stereo_passes_straight_through() {
    MixMatrix m = makeMix(2, Layout::Stereo);

    TEST_ASSERT_EQUAL_FLOAT(1, m.at(0, 0));
    TEST_ASSERT_EQUAL_FLOAT(0, m.at(0, 1));
    TEST_ASSERT_EQUAL_FLOAT(0, m.at(1, 0));
    TEST_ASSERT_EQUAL_FLOAT(1, m.at(1, 1));
}

static void mono_source_plays_on_both_stereo_speakers() {
    MixMatrix m = makeMix(1, Layout::Stereo);

    TEST_ASSERT_EQUAL_FLOAT(1, m.at(0, 0));
    TEST_ASSERT_EQUAL_FLOAT(1, m.at(1, 0));

    m = makeMix(1, Layout::Mono);

    TEST_ASSERT_EQUAL_FLOAT(1, m.at(0, 0));
}

static void stereo_to_mono_averages() {
    MixMatrix m = makeMix(2, Layout::Mono);

    TEST_ASSERT_EQUAL_FLOAT(0.5f, m.at(0, 0));
    TEST_ASSERT_EQUAL_FLOAT(0.5f, m.at(0, 1));
}

static void surround_source_downmixes_to_stereo_without_clipping() {
    MixMatrix m = makeMix(6, Layout::Stereo); // FL FR C LFE BL BR
    const float k = 1.0f / (1.0f + 0.7071f + 0.7071f);

    TEST_ASSERT_FLOAT_WITHIN(0.001f, k, m.at(0, 0));
    TEST_ASSERT_EQUAL_FLOAT(0, m.at(0, 1));
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.7071f * k, m.at(0, 2));
    TEST_ASSERT_EQUAL_FLOAT(0, m.at(0, 3)); // LFE dropped
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.7071f * k, m.at(0, 4));
    TEST_ASSERT_EQUAL_FLOAT(0, m.at(0, 5));
    TEST_ASSERT_FLOAT_WITHIN(0.001f, k, m.at(1, 1));
}

static void seven_one_folds_sides_with_rears() {
    MixMatrix m = makeMix(8, Layout::Stereo); // FL FR C LFE BL BR SL SR

    TEST_ASSERT_EQUAL_FLOAT(m.at(0, 4), m.at(0, 6));
    TEST_ASSERT_EQUAL_FLOAT(m.at(1, 5), m.at(1, 7));
    TEST_ASSERT_EQUAL_FLOAT(0, m.at(0, 7));
}

static void surround_to_mono_sums_everything_but_lfe() {
    MixMatrix m = makeMix(6, Layout::Mono);
    float sum = 0;

    for (size_t i = 0; i < 6; i++)
        sum += m.at(0, i);

    TEST_ASSERT_FLOAT_WITHIN(0.001f, 1.0f, sum);
    TEST_ASSERT_EQUAL_FLOAT(0, m.at(0, 3));
}

static void many_channel_stems_alternate_left_right() {
    MixMatrix m = makeMix(10, Layout::Stereo); // e.g. a multitrack .mogg

    for (size_t i = 0; i < 10; i++) {
        TEST_ASSERT_EQUAL_FLOAT(i % 2 == 0 ? 0.2f : 0.0f, m.at(0, i));
        TEST_ASSERT_EQUAL_FLOAT(i % 2 == 1 ? 0.2f : 0.0f, m.at(1, i));
    }
}

static void mix_frame_applies_gains_and_saturates() {
    MixMatrix m = makeMix(1, Layout::Stereo);
    int16_t in[1] = {1234};
    int16_t out[2] = {0, 0};

    mixFrame(m, in, out);
    TEST_ASSERT_EQUAL_INT16(1234, out[0]);
    TEST_ASSERT_EQUAL_INT16(1234, out[1]);

    MixMatrix boost(1, 1);

    boost.set(0, 0, 2.0f);

    int16_t loud[1] = {30000};
    int16_t o1[1];

    mixFrame(boost, loud, o1);
    TEST_ASSERT_EQUAL_INT16(32767, o1[0]);

    loud[0] = -30000;

    mixFrame(boost, loud, o1);
    TEST_ASSERT_EQUAL_INT16(-32768, o1[0]);
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(parse_and_name_layouts);
    RUN_TEST(stereo_source_on_stereo_passes_straight_through);
    RUN_TEST(mono_source_plays_on_both_stereo_speakers);
    RUN_TEST(stereo_to_mono_averages);
    RUN_TEST(surround_source_downmixes_to_stereo_without_clipping);
    RUN_TEST(seven_one_folds_sides_with_rears);
    RUN_TEST(surround_to_mono_sums_everything_but_lfe);
    RUN_TEST(many_channel_stems_alternate_left_right);
    RUN_TEST(mix_frame_applies_gains_and_saturates);

    return UNITY_END();
}
