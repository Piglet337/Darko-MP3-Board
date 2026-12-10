// test_main.cpp

// Debounced button events: press, hold, release and how long it was held.

#include <unity.h>

#include "button_detector.h"

using namespace darko;
using T = ButtonEventType;

static ButtonDetector* b;

void setUp() { b = new ButtonDetector(30, 1000); }
void tearDown() { delete b; }

static T step(bool raw, uint32_t now) { return b->update(raw, now).type; }

static void nothing_happens_while_released() {
    TEST_ASSERT_EQUAL(T::None, step(false, 0));
    TEST_ASSERT_EQUAL(T::None, step(false, 500));
    TEST_ASSERT_FALSE(b->pressed());
    TEST_ASSERT_EQUAL_UINT32(0, b->heldMs(500));
}

static void bounces_shorter_than_debounce_are_ignored() {
    TEST_ASSERT_EQUAL(T::None, step(true, 100));
    TEST_ASSERT_EQUAL(T::None, step(false, 110));
    TEST_ASSERT_EQUAL(T::None, step(true, 120));
    TEST_ASSERT_EQUAL(T::None, step(false, 140));
    TEST_ASSERT_EQUAL(T::None, step(false, 300));
    TEST_ASSERT_FALSE(b->pressed());
}

static void press_fires_once_after_debounce_and_times_from_the_edge() {
    TEST_ASSERT_EQUAL(T::None, step(true, 100));
    TEST_ASSERT_EQUAL(T::None, step(true, 120));

    const ButtonEvent e = b->update(true, 130);

    TEST_ASSERT_EQUAL(T::Press, e.type);
    TEST_ASSERT_EQUAL_UINT32(30, e.heldMs);
    TEST_ASSERT_EQUAL(T::None, step(true, 140));
    TEST_ASSERT_TRUE(b->pressed());
    TEST_ASSERT_EQUAL_UINT32(400, b->heldMs(500));
}

static void short_press_releases_without_hold() {
    step(true, 0);
    step(true, 30); // press
    step(false, 250);

    const ButtonEvent e = b->update(false, 280);

    TEST_ASSERT_EQUAL(T::Release, e.type);
    TEST_ASSERT_EQUAL_UINT32(250, e.heldMs);
    TEST_ASSERT_FALSE(e.wasHeld);
    TEST_ASSERT_FALSE(b->pressed());
    TEST_ASSERT_EQUAL_UINT32(0, b->heldMs(300));
    TEST_ASSERT_EQUAL_UINT32(250, b->lastHeldMs());
}

static void hold_fires_once_at_the_threshold_then_release_reports_total_time() {
    step(true, 0);
    step(true, 30);
    TEST_ASSERT_EQUAL(T::None, step(true, 999));

    const ButtonEvent h = b->update(true, 1000);

    TEST_ASSERT_EQUAL(T::Hold, h.type);
    TEST_ASSERT_EQUAL_UINT32(1000, h.heldMs);
    TEST_ASSERT_TRUE(b->holding());
    TEST_ASSERT_EQUAL(T::None, step(true, 2000));
    step(false, 2500);

    const ButtonEvent r = b->update(false, 2530);

    TEST_ASSERT_EQUAL(T::Release, r.type);
    TEST_ASSERT_EQUAL_UINT32(2500, r.heldMs);
    TEST_ASSERT_TRUE(r.wasHeld);
    TEST_ASSERT_FALSE(b->holding());
}

static void release_bounce_is_ignored() {
    step(true, 0);
    step(true, 30);
    TEST_ASSERT_EQUAL(T::None, step(false, 200));
    TEST_ASSERT_EQUAL(T::None, step(true, 210)); // contact bounce
    TEST_ASSERT_EQUAL(T::None, step(true, 300));
    TEST_ASSERT_TRUE(b->pressed());
}

static void works_across_the_millis_wraparound() {
    const uint32_t t = 0xFFFFFFF0u;

    step(true, t);
    TEST_ASSERT_EQUAL(T::Press, step(true, t + 30));
    TEST_ASSERT_EQUAL_UINT32(100, b->heldMs(t + 100));
}

static void event_names() {
    TEST_ASSERT_EQUAL_STRING("press", buttonEventName(T::Press));
    TEST_ASSERT_EQUAL_STRING("hold", buttonEventName(T::Hold));
    TEST_ASSERT_EQUAL_STRING("release", buttonEventName(T::Release));
    TEST_ASSERT_EQUAL_STRING("none", buttonEventName(T::None));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(nothing_happens_while_released);
    RUN_TEST(bounces_shorter_than_debounce_are_ignored);
    RUN_TEST(press_fires_once_after_debounce_and_times_from_the_edge);
    RUN_TEST(short_press_releases_without_hold);
    RUN_TEST(hold_fires_once_at_the_threshold_then_release_reports_total_time);
    RUN_TEST(release_bounce_is_ignored);
    RUN_TEST(works_across_the_millis_wraparound);
    RUN_TEST(event_names);

    return UNITY_END();
}
