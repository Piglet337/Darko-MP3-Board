// test_main.cpp

// Fade shapes, LED pattern timing and the pattern library.

#include <unity.h>

#include "led_pattern_library.h"

using namespace darko;

void setUp() {}
void tearDown() {}

// ---- Shapes ---------------------------------------------------------------

static void every_shape_starts_at_0_and_ends_at_1() {
    for (Shape s : {Shape::Linear, Shape::EaseIn, Shape::EaseOut, Shape::EaseInOut, Shape::Bounce}) {
        TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, applyShape(s, 0.0f));
        TEST_ASSERT_FLOAT_WITHIN(0.001f, 1.0f, applyShape(s, 1.0f));
    }
}

static void shapes_have_their_character() {
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.5f, applyShape(Shape::Linear, 0.5f));
    TEST_ASSERT_TRUE(applyShape(Shape::EaseIn, 0.5f) < 0.2f);  // slow start
    TEST_ASSERT_TRUE(applyShape(Shape::EaseOut, 0.5f) > 0.8f); // fast start
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.5f, applyShape(Shape::EaseInOut, 0.5f));
    TEST_ASSERT_TRUE(applyShape(Shape::EaseInOut, 0.25f) < 0.25f);
    // Bounce is not monotonic: it dips after the first impact
    TEST_ASSERT_TRUE(applyShape(Shape::Bounce, 0.5f) < applyShape(Shape::Bounce, 0.36f));
}

static void shape_input_is_clamped() {
    TEST_ASSERT_EQUAL_FLOAT(0, applyShape(Shape::Linear, -1));
    TEST_ASSERT_EQUAL_FLOAT(1, applyShape(Shape::Linear, 2));
}

static void shape_names_round_trip() {
    Shape s;

    TEST_ASSERT_TRUE(parseShape("ease-in-out", s));
    TEST_ASSERT_EQUAL(Shape::EaseInOut, s);
    TEST_ASSERT_TRUE(parseShape("S-CURVE", s)); // alias
    TEST_ASSERT_EQUAL(Shape::EaseInOut, s);
    TEST_ASSERT_TRUE(parseShape("exponential", s));
    TEST_ASSERT_EQUAL(Shape::EaseIn, s);
    TEST_ASSERT_FALSE(parseShape("wobbly", s));
    TEST_ASSERT_EQUAL_STRING("bounce", shapeName(Shape::Bounce));
}

// ---- Wave timing ----------------------------------------------------------

static PatternParams wave(uint32_t rise, uint32_t high, uint32_t fall, uint32_t low, bool rampsIncluded = false) {
    PatternParams p;
    p.riseMs = rise;
    p.highMs = high;
    p.fallMs = fall;
    p.lowMs = low;
    p.riseShape = Shape::Linear;
    p.fallShape = Shape::Linear;
    p.rampsInHighLow = rampsIncluded;

    return p;
}

static void cycle_sums_all_segments_when_ramps_excluded() {
    TEST_ASSERT_EQUAL_UINT32(1000, cycleMs(wave(100, 300, 200, 400)));
}

static void cycle_is_high_plus_low_when_ramps_included() {
    TEST_ASSERT_EQUAL_UINT32(700, cycleMs(wave(100, 300, 200, 400, true)));
}

static void wave_level_follows_rise_high_fall_low() {
    PatternParams p = wave(100, 300, 200, 400);

    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, waveLevel(p, 0));
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.5f, waveLevel(p, 50));   // halfway up
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 1.0f, waveLevel(p, 250));  // high
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.5f, waveLevel(p, 500));  // halfway down
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, waveLevel(p, 800));  // low
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.5f, waveLevel(p, 1050)); // next cycle
}

static void ramps_included_shorten_the_plateaus() {
    PatternParams p = wave(100, 300, 200, 400, true); // plateaus 200 and 200

    TEST_ASSERT_FLOAT_WITHIN(0.001f, 1.0f, waveLevel(p, 250));
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.5f, waveLevel(p, 400)); // halfway down at 300+100
    TEST_ASSERT_FLOAT_WITHIN(0.001f, 0.0f, waveLevel(p, 600));
}

static void blink_has_hard_edges() {
    PatternParams p = wave(0, 500, 0, 500);

    TEST_ASSERT_EQUAL_FLOAT(1, waveLevel(p, 0));
    TEST_ASSERT_EQUAL_FLOAT(1, waveLevel(p, 499));
    TEST_ASSERT_EQUAL_FLOAT(0, waveLevel(p, 500));
}

static void zero_length_cycle_is_steady_max() { TEST_ASSERT_EQUAL_FLOAT(1, waveLevel(wave(0, 0, 0, 0), 1234)); }

// ---- Library --------------------------------------------------------------

static void library_has_the_built_in_patterns() {
    PatternLibrary lib;

    TEST_ASSERT_EQUAL(4, lib.size());
    TEST_ASSERT_EQUAL(1, lib.find("pulse"));
    TEST_ASSERT_EQUAL(2, lib.find("Blink"));
    TEST_ASSERT_EQUAL(3, lib.find("bounce"));
    TEST_ASSERT_EQUAL(4, lib.find("flicker"));
    TEST_ASSERT_EQUAL(PatternKind::Flicker, lib.at(4).params.kind);
    TEST_ASSERT_EQUAL(2, lib.find("2")); // by index ID (1-based)
    TEST_ASSERT_EQUAL(-1, lib.find("9"));
    TEST_ASSERT_EQUAL(-1, lib.find("nope"));
}

static void updating_times_alone_sets_the_period() {
    PatternLibrary lib;
    PatternUpdate u;
    u.highMs = 200;
    u.lowMs = 800;
    std::string err;

    TEST_ASSERT_EQUAL(2, lib.update("blink", u, err));
    TEST_ASSERT_EQUAL_UINT32(1000, cycleMs(lib.at(2).params));
}

static void times_matching_the_period_are_accepted() {
    PatternLibrary lib;
    PatternUpdate u;
    u.highMs = 250;
    u.lowMs = 250;
    u.frequencyHz = 2;
    std::string err;

    TEST_ASSERT_EQUAL(2, lib.update("blink", u, err));
    TEST_ASSERT_EQUAL_UINT32(250, lib.at(2).params.highMs);
}

static void times_not_matching_the_period_cancel_the_change() {
    PatternLibrary lib;
    PatternUpdate u;
    u.highMs = 300;
    u.periodMs = 1000; // 300 + existing low 500 = 800 != 1000
    std::string err;

    TEST_ASSERT_EQUAL(-1, lib.update("blink", u, err));
    TEST_ASSERT_FALSE(err.empty());
    TEST_ASSERT_EQUAL_UINT32(500, lib.at(2).params.highMs); // unchanged
}

static void period_alone_scales_the_times() {
    PatternLibrary lib; // blink = 0/500/0/500
    PatternUpdate u;
    u.frequencyHz = 4; // 250 ms
    std::string err;

    TEST_ASSERT_EQUAL(2, lib.update("blink", u, err));
    TEST_ASSERT_EQUAL_UINT32(125, lib.at(2).params.highMs);
    TEST_ASSERT_EQUAL_UINT32(125, lib.at(2).params.lowMs);
}

static void period_and_frequency_together_are_rejected() {
    PatternLibrary lib;
    PatternUpdate u;
    u.periodMs = 1000;
    u.frequencyHz = 1;
    std::string err;

    TEST_ASSERT_EQUAL(-1, lib.update("blink", u, err));
}

static void ramps_included_need_room_in_high_and_low() {
    PatternLibrary lib;
    PatternUpdate u;
    u.rampsInHighLow = true;
    u.riseMs = 600; // blink high is 500
    std::string err;

    TEST_ASSERT_EQUAL(-1, lib.update("blink", u, err));
}

static void unknown_name_creates_a_custom_pattern() {
    PatternLibrary lib;
    PatternUpdate u;
    u.riseMs = 100;
    u.fallMs = 100;
    u.riseShape = Shape::EaseOut;
    std::string err;
    const int id = lib.update("heartbeat", u, err);

    TEST_ASSERT_EQUAL(5, id);
    TEST_ASSERT_EQUAL(5, lib.find("HEARTBEAT"));
    TEST_ASSERT_EQUAL(Shape::EaseOut, lib.at(5).params.riseShape);
    TEST_ASSERT_EQUAL_UINT32(100, lib.at(5).params.riseMs);
}

static void unknown_index_is_not_created() {
    PatternLibrary lib;
    PatternUpdate u;
    u.highMs = 1;
    std::string err;

    TEST_ASSERT_EQUAL(-1, lib.update("12", u, err));
}

static void flicker_takes_no_period() {
    PatternLibrary lib;
    PatternUpdate u;
    u.periodMs = 500;
    std::string err;

    TEST_ASSERT_EQUAL(-1, lib.update("flicker", u, err));

    PatternUpdate ok;
    ok.lowMs = 10;
    ok.highMs = 90;

    TEST_ASSERT_EQUAL(4, lib.update("flicker", ok, err));
}

static void patterns_know_their_id() {
    PatternLibrary lib;

    for (int id = 1; id <= lib.size(); id++)
        TEST_ASSERT_EQUAL(id, lib.at(id).id);

    PatternUpdate u;
    u.highMs = 100;
    std::string err;
    const int id = lib.update("glow", u, err);

    TEST_ASSERT_EQUAL(5, id);
    TEST_ASSERT_EQUAL(5, lib.at(id).id);
    TEST_ASSERT_EQUAL_STRING("glow", lib.at(id).name.c_str());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(every_shape_starts_at_0_and_ends_at_1);
    RUN_TEST(shapes_have_their_character);
    RUN_TEST(shape_input_is_clamped);
    RUN_TEST(shape_names_round_trip);
    RUN_TEST(cycle_sums_all_segments_when_ramps_excluded);
    RUN_TEST(cycle_is_high_plus_low_when_ramps_included);
    RUN_TEST(wave_level_follows_rise_high_fall_low);
    RUN_TEST(ramps_included_shorten_the_plateaus);
    RUN_TEST(blink_has_hard_edges);
    RUN_TEST(zero_length_cycle_is_steady_max);
    RUN_TEST(library_has_the_built_in_patterns);
    RUN_TEST(updating_times_alone_sets_the_period);
    RUN_TEST(times_matching_the_period_are_accepted);
    RUN_TEST(times_not_matching_the_period_cancel_the_change);
    RUN_TEST(period_alone_scales_the_times);
    RUN_TEST(period_and_frequency_together_are_rejected);
    RUN_TEST(ramps_included_need_room_in_high_and_low);
    RUN_TEST(unknown_name_creates_a_custom_pattern);
    RUN_TEST(unknown_index_is_not_created);
    RUN_TEST(flicker_takes_no_period);
    RUN_TEST(patterns_know_their_id);

    return UNITY_END();
}
