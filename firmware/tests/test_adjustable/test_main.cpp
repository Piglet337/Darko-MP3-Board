// test_main.cpp

// Ranged setting used for volume, speed and skip amount.

#include <unity.h>

#include "adjustable.h"

using darko::Adjustable;

void setUp() {}
void tearDown() {}

static void starts_at_default() {
    Adjustable a(0, 100, 5, 25);

    TEST_ASSERT_EQUAL_FLOAT(25, a.value());
    TEST_ASSERT_EQUAL_FLOAT(0, a.min());
    TEST_ASSERT_EQUAL_FLOAT(100, a.max());
    TEST_ASSERT_EQUAL_FLOAT(5, a.step());
    TEST_ASSERT_EQUAL_FLOAT(25, a.defaultValue());
}

static void set_current_clamps_to_range() {
    Adjustable a(0, 100, 5, 25);

    TEST_ASSERT_EQUAL_FLOAT(40, a.set(40));
    TEST_ASSERT_EQUAL_FLOAT(100, a.set(150));
    TEST_ASSERT_EQUAL_FLOAT(0, a.set(-3));
}

static void up_and_down_move_by_step_and_stop_at_limits() {
    Adjustable a(0, 10, 4, 4);

    TEST_ASSERT_EQUAL_FLOAT(8, a.up());
    TEST_ASSERT_EQUAL_FLOAT(10, a.up());
    TEST_ASSERT_EQUAL_FLOAT(10, a.up());
    TEST_ASSERT_EQUAL_FLOAT(6, a.down());
    TEST_ASSERT_EQUAL_FLOAT(2, a.down());
    TEST_ASSERT_EQUAL_FLOAT(0, a.down());
    TEST_ASSERT_EQUAL_FLOAT(0, a.down());
}

static void fractional_steps_do_not_drift() {
    Adjustable a(0.5f, 2.0f, 0.1f, 1.0f);

    for (int i = 0; i < 3; i++)
        a.up();

    TEST_ASSERT_EQUAL_FLOAT(1.3f, a.value());

    for (int i = 0; i < 30; i++)
        a.up();

    TEST_ASSERT_EQUAL_FLOAT(2.0f, a.value());
}

static void reset_returns_to_default() {
    Adjustable a(0, 100, 5, 25);

    a.set(80);
    TEST_ASSERT_EQUAL_FLOAT(25, a.reset());
}

static void set_default_is_clamped_and_used_by_reset() {
    Adjustable a(0, 100, 5, 25);

    TEST_ASSERT_TRUE(a.setDefault(60));
    TEST_ASSERT_EQUAL_FLOAT(60, a.defaultValue());
    TEST_ASSERT_EQUAL_FLOAT(25, a.value()); // current unchanged
    a.setDefault(500);
    TEST_ASSERT_EQUAL_FLOAT(100, a.defaultValue());
    TEST_ASSERT_EQUAL_FLOAT(100, a.reset());
}

static void set_max_clamps_current_and_default() {
    Adjustable a(0, 100, 5, 50);

    a.set(90);
    TEST_ASSERT_TRUE(a.setMax(70));
    TEST_ASSERT_EQUAL_FLOAT(70, a.max());
    TEST_ASSERT_EQUAL_FLOAT(70, a.value());
    TEST_ASSERT_EQUAL_FLOAT(50, a.defaultValue());
    a.setMax(30);
    TEST_ASSERT_EQUAL_FLOAT(30, a.defaultValue());
}

static void set_min_clamps_current_and_default() {
    Adjustable a(0, 100, 5, 20);

    a.set(10);
    TEST_ASSERT_TRUE(a.setMin(15));
    TEST_ASSERT_EQUAL_FLOAT(15, a.value());
    TEST_ASSERT_EQUAL_FLOAT(20, a.defaultValue());
}

static void rejects_min_above_max_and_max_below_min() {
    Adjustable a(10, 20, 1, 15);

    TEST_ASSERT_FALSE(a.setMin(25));
    TEST_ASSERT_FALSE(a.setMax(5));
    TEST_ASSERT_EQUAL_FLOAT(10, a.min());
    TEST_ASSERT_EQUAL_FLOAT(20, a.max());
}

static void set_interval_rejects_non_positive() {
    Adjustable a(0, 100, 5, 25);

    TEST_ASSERT_TRUE(a.setStep(10));
    TEST_ASSERT_EQUAL_FLOAT(35, a.up());
    TEST_ASSERT_FALSE(a.setStep(0));
    TEST_ASSERT_FALSE(a.setStep(-1));
    TEST_ASSERT_EQUAL_FLOAT(10, a.step());
}

static void constructor_sanitises_bad_ranges() {
    Adjustable a(100, 0, -5,
                 500); // swapped range, bad step, default out of range

    TEST_ASSERT_EQUAL_FLOAT(0, a.min());
    TEST_ASSERT_EQUAL_FLOAT(100, a.max());
    TEST_ASSERT_TRUE(a.step() > 0);
    TEST_ASSERT_EQUAL_FLOAT(100, a.value());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(starts_at_default);
    RUN_TEST(set_current_clamps_to_range);
    RUN_TEST(up_and_down_move_by_step_and_stop_at_limits);
    RUN_TEST(fractional_steps_do_not_drift);
    RUN_TEST(reset_returns_to_default);
    RUN_TEST(set_default_is_clamped_and_used_by_reset);
    RUN_TEST(set_max_clamps_current_and_default);
    RUN_TEST(set_min_clamps_current_and_default);
    RUN_TEST(rejects_min_above_max_and_max_below_min);
    RUN_TEST(set_interval_rejects_non_positive);
    RUN_TEST(constructor_sanitises_bad_ranges);

    return UNITY_END();
}
