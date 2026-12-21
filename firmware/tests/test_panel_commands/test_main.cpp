// test_main.cpp

// Console commands for buttons, LEDs and LED patterns.

#include <unity.h>

#include "../support/fake_backend.h"
#include "button_panel.h"
#include "commands.h"

using namespace darko;

static FakeBackend* fb;
static Playlist* pl;
static PlayerController* ctl;
static ButtonPanel* panel;
static CommandProcessor* cmd;
static uint32_t clockMs;

static RandomFn zero() {
    return [](uint32_t) { return 0u; };
}

void setUp() {
    fb = new FakeBackend();
    pl = new Playlist();

    pl->setTracks({"a.wav"});

    ctl = new PlayerController(*fb, *pl, zero());
    clockMs = 0;
    panel = new ButtonPanel(
        {
            {1, 7, 15, "play", Action::Restart, Action::Stop},
            {2, 16, 17, "", Action::TogglePause, Action::Stop},
            {3, 18, 8, "", Action::Next, Action::None},
            {4, 41, 42, "", Action::VolumeUp, Action::None},
        },
        zero(), [] { return clockMs; });
    cmd = new CommandProcessor(*ctl, zero(), panel);
}

void tearDown() {
    delete cmd;
    delete panel;
    delete ctl;
    delete pl;
    delete fb;
}

static bool ok(const std::string& r) { return r.rfind("ok", 0) == 0; }
static bool err(const std::string& r) { return r.rfind("error", 0) == 0; }
static bool has(const std::string& r, const char* s) { return r.find(s) != std::string::npos; }
static float lvl(size_t i) { return panel->leds.level(i, clockMs); }

static void buttons_lists_ports_pins_and_functions() {
    std::string r = cmd->execute("buttons");

    TEST_ASSERT_TRUE(ok(r));
    TEST_ASSERT_TRUE(has(r, "p1"));
    TEST_ASSERT_TRUE(has(r, "gpio7"));
    TEST_ASSERT_TRUE(has(r, "play"));
    TEST_ASSERT_TRUE(has(r, "hold stop"));
    TEST_ASSERT_TRUE(has(r, "vol_up"));
}

static void buttons_shows_switch_state_and_held_time() {
    TEST_ASSERT_TRUE(has(cmd->execute("buttons"), "p1  switch gpio7"));
    TEST_ASSERT_TRUE(has(cmd->execute("buttons"), "switch released"));

    clockMs = 100;

    panel->feed(0, true);

    clockMs = 130;

    TEST_ASSERT_EQUAL(ButtonEventType::Press, panel->feed(0, true).type);

    clockMs = 600;

    TEST_ASSERT_TRUE(has(cmd->execute("buttons"), "switch pressed 500 ms"));

    clockMs = 1100;

    TEST_ASSERT_EQUAL(ButtonEventType::Hold, panel->feed(0, true).type);
    TEST_ASSERT_TRUE(has(cmd->execute("buttons"), "switch pressed 1000 ms, holding"));

    clockMs = 1300;

    panel->feed(0, false);

    clockMs = 1330;
    const ButtonEvent e = panel->feed(0, false);

    TEST_ASSERT_EQUAL(ButtonEventType::Release, e.type);
    TEST_ASSERT_EQUAL_UINT32(1200, e.heldMs);
    TEST_ASSERT_TRUE(has(cmd->execute("buttons"), "switch released (last press 1200 ms)"));
}

static void led_on_off_and_toggles() {
    TEST_ASSERT_TRUE(ok(cmd->execute("led all on")));
    TEST_ASSERT_EQUAL_FLOAT(50, lvl(3));
    TEST_ASSERT_TRUE(ok(cmd->execute("led p1 off")));
    TEST_ASSERT_EQUAL_FLOAT(0, lvl(0));
    cmd->execute("led p1 toggle"); // default on/off
    TEST_ASSERT_EQUAL_FLOAT(50, lvl(0));
    TEST_ASSERT_TRUE(ok(cmd->execute("led playback toggle maxoff")));
    TEST_ASSERT_EQUAL_FLOAT(100, lvl(0));
    TEST_ASSERT_EQUAL_FLOAT(100, lvl(1));
    TEST_ASSERT_EQUAL_FLOAT(50, lvl(2));
    cmd->execute("led p3 bright min 10");
    cmd->execute("led p3 toggle maxmin");
    cmd->execute("led p3 toggle maxmin");
    TEST_ASSERT_EQUAL_FLOAT(10, lvl(2));
    TEST_ASSERT_TRUE(err(cmd->execute("led p1 toggle sideways")));
}

static void led_brightness_commands() {
    cmd->execute("led all on");
    TEST_ASSERT_TRUE(ok(cmd->execute("led next bright 70")));
    TEST_ASSERT_EQUAL_FLOAT(70, lvl(2));
    cmd->execute("led next bright up");
    TEST_ASSERT_EQUAL_FLOAT(80, lvl(2));
    cmd->execute("led next bright max 60");
    TEST_ASSERT_EQUAL_FLOAT(60, lvl(2));
    cmd->execute("led next bright step 5");
    cmd->execute("led next bright down");
    TEST_ASSERT_EQUAL_FLOAT(55, lvl(2));
    cmd->execute("led next bright default 20");
    cmd->execute("led next bright reset");
    TEST_ASSERT_EQUAL_FLOAT(20, lvl(2));
    TEST_ASSERT_TRUE(err(cmd->execute("led next bright min 90")));

    std::string r = cmd->execute("led p3 bright");

    TEST_ASSERT_TRUE(has(r, "max 60"));
}

static void led_patterns_by_name_or_id() {
    TEST_ASSERT_TRUE(ok(cmd->execute("led navigation pattern blink")));
    TEST_ASSERT_EQUAL_FLOAT(100, lvl(2));

    clockMs = 600;

    TEST_ASSERT_EQUAL_FLOAT(0, lvl(2));
    TEST_ASSERT_TRUE(ok(cmd->execute("led p1 pattern 1")));
    TEST_ASSERT_TRUE(has(cmd->execute("led p1 status"), "pulse"));
    TEST_ASSERT_TRUE(err(cmd->execute("led p1 pattern nope")));
}

static void led_sync_command() {
    TEST_ASSERT_TRUE(ok(cmd->execute("led p2 sync off")));
    TEST_ASSERT_FALSE(panel->leds.synced(1));
    TEST_ASSERT_TRUE(panel->leds.synced(0));
    TEST_ASSERT_TRUE(has(cmd->execute("led p2 status"), "async"));
    TEST_ASSERT_TRUE(ok(cmd->execute("led all sync on")));
    TEST_ASSERT_TRUE(panel->leds.synced(1));
    TEST_ASSERT_TRUE(err(cmd->execute("led all sync maybe")));
}

static void led_errors() {
    TEST_ASSERT_TRUE(err(cmd->execute("led")));
    TEST_ASSERT_TRUE(err(cmd->execute("led p9 on")));
    TEST_ASSERT_TRUE(err(cmd->execute("led all dance")));
    TEST_ASSERT_TRUE(err(cmd->execute("led all")));
}

static void patterns_list_and_show() {
    std::string r = cmd->execute("patterns");

    TEST_ASSERT_TRUE(has(r, "1 pulse"));
    TEST_ASSERT_TRUE(has(r, "4 flicker"));
    TEST_ASSERT_TRUE(has(cmd->execute("pattern pulse"), "rise 1000 ms ease-in-out"));
    TEST_ASSERT_TRUE(err(cmd->execute("pattern nope")));
}

static void pattern_parameters_are_checked_against_period() {
    TEST_ASSERT_TRUE(ok(cmd->execute("pattern blink high 250 low 250 freq 2")));
    TEST_ASSERT_TRUE(err(cmd->execute("pattern blink high 300 period 1000")));
    TEST_ASSERT_TRUE(ok(cmd->execute("pattern blink period 1000"))); // scales to 500/500
    TEST_ASSERT_TRUE(has(cmd->execute("pattern blink"), "high 500 ms"));
}

static void pattern_shapes_ramps_and_type() {
    TEST_ASSERT_TRUE(ok(cmd->execute("pattern pulse shape linear")));
    TEST_ASSERT_TRUE(has(cmd->execute("pattern pulse"), "rise 1000 ms linear"));
    TEST_ASSERT_TRUE(ok(cmd->execute("pattern pulse rise-shape ease-in fall-shape bounce")));
    TEST_ASSERT_TRUE(ok(cmd->execute("pattern pulse ramps in high 1000 low 1000")));
    TEST_ASSERT_TRUE(has(cmd->execute("pattern pulse"), "ramps inside"));
    TEST_ASSERT_TRUE(ok(cmd->execute("pattern sparkle type flicker low 10 high 60")));
}

static void unknown_pattern_with_parameters_is_created() {
    std::string r = cmd->execute("pattern heartbeat rise 100 high 50 fall 300 low 550 shape ease-out");

    TEST_ASSERT_TRUE(ok(r));
    TEST_ASSERT_TRUE(has(r, "5 heartbeat"));
    TEST_ASSERT_TRUE(ok(cmd->execute("led p1 pattern heartbeat")));
    TEST_ASSERT_TRUE(ok(cmd->execute("led p2 pattern 5")));
}

static void bad_pattern_parameters_are_rejected() {
    TEST_ASSERT_TRUE(err(cmd->execute("pattern blink rise abc")));
    TEST_ASSERT_TRUE(err(cmd->execute("pattern blink wobble 3")));
    TEST_ASSERT_TRUE(err(cmd->execute("pattern blink rise")));
    TEST_ASSERT_TRUE(err(cmd->execute("pattern blink shape wiggly")));
    TEST_ASSERT_TRUE(err(cmd->execute("pattern blink rise -5")));
}

static void without_a_panel_led_commands_explain_why() {
    CommandProcessor bare(*ctl, zero());

    TEST_ASSERT_TRUE(err(bare.execute("led all on")));
    TEST_ASSERT_TRUE(err(bare.execute("buttons")));
}

static void help_with_a_panel_lists_button_commands() {
    std::string r = cmd->execute("help");

    TEST_ASSERT_TRUE(has(r, "led <buttons> on"));
    TEST_ASSERT_TRUE(has(r, "patterns"));
    TEST_ASSERT_TRUE(has(r, "version | ping"));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(help_with_a_panel_lists_button_commands);
    RUN_TEST(buttons_lists_ports_pins_and_functions);
    RUN_TEST(buttons_shows_switch_state_and_held_time);
    RUN_TEST(led_on_off_and_toggles);
    RUN_TEST(led_brightness_commands);
    RUN_TEST(led_patterns_by_name_or_id);
    RUN_TEST(led_sync_command);
    RUN_TEST(led_errors);
    RUN_TEST(patterns_list_and_show);
    RUN_TEST(pattern_parameters_are_checked_against_period);
    RUN_TEST(pattern_shapes_ramps_and_type);
    RUN_TEST(unknown_pattern_with_parameters_is_created);
    RUN_TEST(bad_pattern_parameters_are_rejected);
    RUN_TEST(without_a_panel_led_commands_explain_why);

    return UNITY_END();
}
