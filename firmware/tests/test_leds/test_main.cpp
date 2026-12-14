// test_main.cpp

// LED controller: on/off, toggles, brightness and patterns per LED.

#include <unity.h>

#include "led_controller.h"

using namespace darko;
using Idx = std::vector<size_t>;

static PatternLibrary* lib;
static LedController* leds;
static std::vector<uint32_t> randoms;
static size_t ri;

void setUp() {
    lib = new PatternLibrary();
    randoms = {500};
    ri = 0;
    leds = new LedController(3, *lib, [](uint32_t bound) { return randoms[ri++ % randoms.size()] % bound; });
}

void tearDown() {
    delete leds;
    delete lib;
}

static const Idx kAll = {0, 1, 2};

static void leds_start_off() {
    for (size_t i = 0; i < 3; i++)
        TEST_ASSERT_EQUAL_FLOAT(0, leds->level(i, 0));
}

static void on_uses_current_brightness_and_off_turns_off() {
    leds->on({0});
    TEST_ASSERT_EQUAL_FLOAT(50, leds->level(0, 0));
    TEST_ASSERT_EQUAL_FLOAT(0, leds->level(1, 0));
    leds->off({0});
    TEST_ASSERT_EQUAL_FLOAT(0, leds->level(0, 0));
}

static void toggle_on_off() {
    leds->toggle({0}, ToggleMode::OnOff);
    TEST_ASSERT_EQUAL_FLOAT(50, leds->level(0, 0));
    leds->toggle({0}, ToggleMode::OnOff);
    TEST_ASSERT_EQUAL_FLOAT(0, leds->level(0, 0));
}

static void toggle_max_off() {
    leds->toggle({0}, ToggleMode::MaxOff);
    TEST_ASSERT_EQUAL_FLOAT(100, leds->level(0, 0));
    leds->toggle({0}, ToggleMode::MaxOff);
    TEST_ASSERT_EQUAL_FLOAT(0, leds->level(0, 0));
}

static void toggle_max_min() {
    leds->adjustBrightness({0}, Adjust::SetMin, 10);
    leds->toggle({0}, ToggleMode::MaxMin);
    TEST_ASSERT_EQUAL_FLOAT(100, leds->level(0, 0));
    leds->toggle({0}, ToggleMode::MaxMin);
    TEST_ASSERT_EQUAL_FLOAT(10, leds->level(0, 0));
    leds->toggle({0}, ToggleMode::MaxMin);
    TEST_ASSERT_EQUAL_FLOAT(100, leds->level(0, 0));
}

static void brightness_set_options() {
    leds->on(kAll);
    leds->adjustBrightness({0}, Adjust::Set, 70);
    TEST_ASSERT_EQUAL_FLOAT(70, leds->level(0, 0));
    TEST_ASSERT_EQUAL_FLOAT(50, leds->level(1, 0)); // only the selected LED
    leds->adjustBrightness({0}, Adjust::Up);
    TEST_ASSERT_EQUAL_FLOAT(80, leds->level(0, 0));
    leds->adjustBrightness({0}, Adjust::SetMax, 60);
    TEST_ASSERT_EQUAL_FLOAT(60, leds->level(0, 0));
    leds->adjustBrightness({0}, Adjust::SetStep, 25);
    leds->adjustBrightness({0}, Adjust::Down);
    TEST_ASSERT_EQUAL_FLOAT(35, leds->level(0, 0));
    leds->adjustBrightness({0}, Adjust::SetDefault, 40);
    leds->adjustBrightness({0}, Adjust::Reset);
    TEST_ASSERT_EQUAL_FLOAT(40, leds->level(0, 0));
}

static void invalid_brightness_change_leaves_every_led_alone() {
    leds->adjustBrightness({1}, Adjust::SetMax, 30);
    TEST_ASSERT_FALSE(leds->adjustBrightness(kAll, Adjust::SetMin, 40)); // above LED 1's max
    TEST_ASSERT_EQUAL_FLOAT(0, leds->brightness(0).min());
}

static void blink_pattern_swings_between_min_and_max() {
    leds->adjustBrightness({0}, Adjust::SetMin, 20);
    TEST_ASSERT_TRUE(leds->setPattern({0}, lib->find("blink"), 1000));
    TEST_ASSERT_EQUAL_FLOAT(100, leds->level(0, 1000));
    TEST_ASSERT_EQUAL_FLOAT(20, leds->level(0, 1500));
    TEST_ASSERT_EQUAL_FLOAT(100, leds->level(0, 2000));
}

static void patterns_started_together_stay_in_sync_but_use_own_range() {
    leds->adjustBrightness({1}, Adjust::SetMax, 40);
    leds->setPattern(kAll, lib->find("pulse"), 0);
    TEST_ASSERT_FLOAT_WITHIN(0.01f, 50, leds->level(0, 500));
    TEST_ASSERT_FLOAT_WITHIN(0.01f, 20, leds->level(1, 500));
    TEST_ASSERT_FLOAT_WITHIN(0.01f, leds->level(0, 1700), leds->level(2, 1700));
}

static void editing_a_pattern_changes_leds_using_it() {
    leds->setPattern({0}, lib->find("blink"), 0);

    PatternUpdate u;
    u.highMs = 100;
    u.lowMs = 100;
    std::string err;

    lib->update("blink", u, err);
    TEST_ASSERT_EQUAL_FLOAT(0, leds->level(0, 150));
}

static void unknown_pattern_is_rejected() { TEST_ASSERT_FALSE(leds->setPattern({0}, 99, 0)); }

static void on_or_toggle_stops_a_pattern() {
    leds->setPattern({0, 1}, lib->find("blink"), 0);
    leds->on({0});
    TEST_ASSERT_EQUAL_FLOAT(50, leds->level(0, 600));
    leds->toggle({1}, ToggleMode::OnOff); // pattern counts as lit
    TEST_ASSERT_EQUAL_FLOAT(0, leds->level(1, 0));
}

static void flicker_holds_random_levels_for_random_times() {
    randoms = {500, 0, 250, 0}; // level 50%, hold low(40), level 25%, ...

    leds->setPattern({0}, lib->find("flicker"), 0);
    TEST_ASSERT_FLOAT_WITHIN(0.5f, 50, leds->level(0, 0));
    TEST_ASSERT_FLOAT_WITHIN(0.5f, 50, leds->level(0, 39));
    TEST_ASSERT_FLOAT_WITHIN(0.5f, 25, leds->level(0, 40));
}

static void out_of_range_indices_are_ignored() {
    leds->on({0, 7});
    TEST_ASSERT_EQUAL_FLOAT(50, leds->level(0, 0));
}

// LED 0 stays on blink; LED 1 goes blink -> pulse -> blink at t=1250.
static void synced_leds_rejoin_the_global_phase() {
    const int blink = lib->find("blink");
    const int pulse = lib->find("pulse");

    leds->setPattern({0, 1}, blink, 0);
    leds->setPattern({1}, pulse, 300);
    leds->setPattern({1}, blink, 1250);
    TEST_ASSERT_TRUE(leds->synced(1)); // default
    // Without global sync LED 1 would restart at 1250 and be high at 1600.
    TEST_ASSERT_EQUAL_FLOAT(100, leds->level(1, 1250)); // 1250 % 1000 = 250: high half
    TEST_ASSERT_EQUAL_FLOAT(0, leds->level(0, 1600));
    TEST_ASSERT_EQUAL_FLOAT(0, leds->level(1, 1600));
}

static void unsynced_led_restarts_the_pattern_when_set() {
    const int blink = lib->find("blink");

    leds->setSync({1}, false);
    TEST_ASSERT_FALSE(leds->synced(1));
    leds->setPattern({0, 1}, blink, 0);
    leds->setPattern({1}, blink, 1600); // LED 0 is in its low half at 1600
    TEST_ASSERT_EQUAL_FLOAT(0, leds->level(0, 1600));
    TEST_ASSERT_EQUAL_FLOAT(100, leds->level(1, 1600)); // LED 1 starts at its high
}

static void describe_reports_mode() {
    TEST_ASSERT_EQUAL_STRING("off", leds->describe(0).c_str());
    leds->on({0});
    TEST_ASSERT_EQUAL_STRING("on 50%", leds->describe(0).c_str());
    leds->setPattern({0}, lib->find("pulse"), 0);
    TEST_ASSERT_EQUAL_STRING("pattern pulse (0-100%)", leds->describe(0).c_str());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(leds_start_off);
    RUN_TEST(on_uses_current_brightness_and_off_turns_off);
    RUN_TEST(toggle_on_off);
    RUN_TEST(toggle_max_off);
    RUN_TEST(toggle_max_min);
    RUN_TEST(brightness_set_options);
    RUN_TEST(invalid_brightness_change_leaves_every_led_alone);
    RUN_TEST(blink_pattern_swings_between_min_and_max);
    RUN_TEST(patterns_started_together_stay_in_sync_but_use_own_range);
    RUN_TEST(editing_a_pattern_changes_leds_using_it);
    RUN_TEST(unknown_pattern_is_rejected);
    RUN_TEST(on_or_toggle_stops_a_pattern);
    RUN_TEST(flicker_holds_random_levels_for_random_times);
    RUN_TEST(out_of_range_indices_are_ignored);
    RUN_TEST(synced_leds_rejoin_the_global_phase);
    RUN_TEST(unsynced_led_restarts_the_pattern_when_set);
    RUN_TEST(describe_reports_mode);

    return UNITY_END();
}
