// test_main.cpp

// Button definitions, their actions/groups and button selection.

#include <unity.h>

#include "../support/fake_backend.h"
#include "buttons.h"

using namespace darko;
using Idx = std::vector<size_t>;

static std::vector<ButtonDef> defs;

void setUp() {
    defs = {
        {1, 7, 15, "play", Action::Restart, Action::Stop},  {2, 16, 17, "", Action::TogglePause, Action::Stop},
        {3, 18, 8, "", Action::Next, Action::None},         {4, 9, 14, "", Action::Previous, Action::None},
        {5, 21, 47, "", Action::SkipForward, Action::None}, {6, 39, 40, "", Action::SkipBackward, Action::None},
        {7, 41, 42, "", Action::VolumeUp, Action::None},    {8, 1, 2, "", Action::SpeedUp, Action::None},
    };
}
void tearDown() {}

static Idx sel(const char* s) {
    std::string err;

    return selectButtons(defs, s, err);
}

static bool fails(const char* s) {
    std::string err;

    return selectButtons(defs, s, err).empty() && !err.empty();
}

static void action_names_round_trip() {
    Action a;

    TEST_ASSERT_TRUE(parseAction("vol_up", a));
    TEST_ASSERT_EQUAL(Action::VolumeUp, a);
    TEST_ASSERT_TRUE(parseAction("TOGGLE", a));
    TEST_ASSERT_EQUAL(Action::TogglePause, a);
    TEST_ASSERT_FALSE(parseAction("dance", a));
    TEST_ASSERT_EQUAL_STRING("skip_reset", actionName(Action::SkipReset));
}

static void actions_belong_to_groups() {
    TEST_ASSERT_TRUE(actionGroups(Action::Stop) & Group::Playback);
    TEST_ASSERT_TRUE(actionGroups(Action::Random) & Group::Intertrack);
    TEST_ASSERT_TRUE(actionGroups(Action::SkipUp) & Group::Intratrack);
    TEST_ASSERT_TRUE(actionGroups(Action::VolumeReset) & Group::Volume);
    TEST_ASSERT_TRUE(actionGroups(Action::SpeedDown) & Group::Speed);
    TEST_ASSERT_FALSE(actionGroups(Action::Next) & Group::Playback);
}

static void label_defaults_to_the_press_action() {
    TEST_ASSERT_EQUAL_STRING("play", buttonLabel(defs[0]).c_str());
    TEST_ASSERT_EQUAL_STRING("next", buttonLabel(defs[2]).c_str());
}

static void select_all() { TEST_ASSERT_EQUAL(8, sel("all").size()); }

static void select_individual_by_port() { TEST_ASSERT_TRUE((sel("p3") == Idx{2})); }

static void select_port_list_and_range() {
    TEST_ASSERT_TRUE((sel("port1-3") == Idx{0, 1, 2}));
    TEST_ASSERT_TRUE((sel("p8,p2") == Idx{1, 7}));
}

static void select_by_gpio_of_switch_or_led() {
    TEST_ASSERT_TRUE((sel("gpio17") == Idx{1}));
    TEST_ASSERT_TRUE((sel("g7") == Idx{0}));
}

static void select_by_label() {
    TEST_ASSERT_TRUE((sel("play") == Idx{0}));
    TEST_ASSERT_TRUE((sel("NEXT") == Idx{2}));
}

static void select_by_group() {
    TEST_ASSERT_TRUE((sel("playback") == Idx{0, 1}));
    TEST_ASSERT_TRUE((sel("navigation") == Idx{2, 3, 4, 5}));
    TEST_ASSERT_TRUE((sel("intertrack") == Idx{2, 3}));
    TEST_ASSERT_TRUE((sel("intratrack") == Idx{4, 5}));
    TEST_ASSERT_TRUE((sel("adjustment") == Idx{6, 7}));
    TEST_ASSERT_TRUE((sel("volume") == Idx{6}));
    TEST_ASSERT_TRUE((sel("speed") == Idx{7}));
}

static void select_mixed_list_without_duplicates() { TEST_ASSERT_TRUE((sel("p1, volume ,g39,p1") == Idx{0, 5, 6})); }

static void bad_selectors_report_errors() {
    TEST_ASSERT_TRUE(fails("p9"));
    TEST_ASSERT_TRUE(fails("banana"));
    TEST_ASSERT_TRUE(fails(""));
    TEST_ASSERT_TRUE(fails("p3-1"));
    TEST_ASSERT_TRUE(fails("p1,nope"));
}

static void actions_drive_the_player() {
    FakeBackend fb;
    Playlist pl;

    pl.setTracks({"a.wav", "b.wav"});

    PlayerController player(fb, pl, [](uint32_t) { return 0u; });

    TEST_ASSERT_TRUE(performAction(Action::Play, player));
    TEST_ASSERT_EQUAL(PlayState::Playing, player.state());
    performAction(Action::Next, player);
    TEST_ASSERT_EQUAL_STRING("b.wav", fb.opened.back().c_str());
    performAction(Action::VolumeUp, player);
    TEST_ASSERT_EQUAL_FLOAT(30, fb.volume);
    performAction(Action::SpeedDown, player);
    TEST_ASSERT_EQUAL_FLOAT(0.9f, fb.speed);
    performAction(Action::TogglePause, player);
    TEST_ASSERT_EQUAL(PlayState::Paused, player.state());
    performAction(Action::Stop, player);
    TEST_ASSERT_EQUAL(PlayState::Idle, player.state());
    TEST_ASSERT_FALSE(performAction(Action::None, player));
}

static void events_map_to_press_and_hold_actions() {
    const ButtonDef withHold{1, 7, 15, "", Action::Restart, Action::Stop};
    const ButtonDef noHold{3, 18, 8, "", Action::Next, Action::None};
    ButtonEvent e;
    e.type = ButtonEventType::Press;

    TEST_ASSERT_EQUAL(Action::None, actionForEvent(withHold, e));

    e.type = ButtonEventType::Hold;

    TEST_ASSERT_EQUAL(Action::Stop, actionForEvent(withHold, e));
    TEST_ASSERT_EQUAL(Action::Next, actionForEvent(noHold, e));

    e.type = ButtonEventType::Release;
    e.wasHeld = false;

    TEST_ASSERT_EQUAL(Action::Restart, actionForEvent(withHold, e));

    e.wasHeld = true; // the hold already ran its action

    TEST_ASSERT_EQUAL(Action::None, actionForEvent(withHold, e));

    e.type = ButtonEventType::None;

    TEST_ASSERT_EQUAL(Action::None, actionForEvent(noHold, e));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(action_names_round_trip);
    RUN_TEST(actions_belong_to_groups);
    RUN_TEST(label_defaults_to_the_press_action);
    RUN_TEST(select_all);
    RUN_TEST(select_individual_by_port);
    RUN_TEST(select_port_list_and_range);
    RUN_TEST(select_by_gpio_of_switch_or_led);
    RUN_TEST(select_by_label);
    RUN_TEST(select_by_group);
    RUN_TEST(select_mixed_list_without_duplicates);
    RUN_TEST(bad_selectors_report_errors);
    RUN_TEST(actions_drive_the_player);
    RUN_TEST(events_map_to_press_and_hold_actions);

    return UNITY_END();
}
