// test_main.cpp

// Text commands (serial console) mapped onto the player controller.

#include <unity.h>

#include "../support/fake_backend.h"
#include "commands.h"

using namespace darko;

static FakeBackend* fb;
static Playlist* pl;
static PlayerController* ctl;
static CommandProcessor* cmd;

void setUp() {
    fb = new FakeBackend();
    pl = new Playlist();

    pl->setTracks({"a.wav", "b.wav", "c.wav"});

    ctl = new PlayerController(*fb, *pl, [](uint32_t) { return 0u; });
    cmd = new CommandProcessor(*ctl, [](uint32_t) { return 0u; });
}

void tearDown() {
    delete cmd;
    delete ctl;
    delete pl;
    delete fb;
}

static bool ok(const std::string& r) { return r.rfind("ok", 0) == 0; }
static bool err(const std::string& r) { return r.rfind("error", 0) == 0; }
static bool has(const std::string& r, const char* s) { return r.find(s) != std::string::npos; }

static void playback_commands() {
    TEST_ASSERT_TRUE(ok(cmd->execute("play")));
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
    TEST_ASSERT_TRUE(ok(cmd->execute("pause")));
    TEST_ASSERT_EQUAL(PlayState::Paused, ctl->state());
    TEST_ASSERT_TRUE(ok(cmd->execute("resume")));
    TEST_ASSERT_TRUE(ok(cmd->execute("toggle")));
    TEST_ASSERT_EQUAL(PlayState::Paused, ctl->state());
    TEST_ASSERT_TRUE(ok(cmd->execute("restart")));
    TEST_ASSERT_EQUAL(2, fb->opened.size());
    TEST_ASSERT_TRUE(ok(cmd->execute("stop")));
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
}

static void commands_are_case_and_space_insensitive() {
    TEST_ASSERT_TRUE(ok(cmd->execute("  PLAY \r\n")));
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
}

static void unknown_or_impossible_commands_report_errors() {
    TEST_ASSERT_TRUE(err(cmd->execute("dance")));
    TEST_ASSERT_TRUE(err(cmd->execute("pause"))); // nothing playing
    TEST_ASSERT_TRUE(err(cmd->execute("vol sideways")));
    TEST_ASSERT_TRUE(err(cmd->execute("vol set"))); // missing value
    TEST_ASSERT_TRUE(err(cmd->execute("vol set loud")));
}

static void empty_line_is_ignored() { TEST_ASSERT_EQUAL_STRING("", cmd->execute("   ").c_str()); }

static void track_navigation_commands() {
    cmd->execute("play");
    cmd->execute("next");
    TEST_ASSERT_EQUAL_STRING("b.wav", fb->opened.back().c_str());
    cmd->execute("prev");
    TEST_ASSERT_EQUAL_STRING("a.wav", fb->opened.back().c_str());
    TEST_ASSERT_TRUE(ok(cmd->execute("select 3"))); // 1-based for people
    TEST_ASSERT_EQUAL_STRING("c.wav", fb->opened.back().c_str());
    TEST_ASSERT_TRUE(ok(cmd->execute("select b.wav")));
    TEST_ASSERT_EQUAL_STRING("b.wav", fb->opened.back().c_str());
    TEST_ASSERT_TRUE(err(cmd->execute("select 0")));
    TEST_ASSERT_TRUE(err(cmd->execute("select 9")));
    TEST_ASSERT_TRUE(ok(cmd->execute("random")));
}

static void select_accepts_names_with_spaces() {
    pl->setTracks({"my song.wav", "z.wav"});
    TEST_ASSERT_TRUE(ok(cmd->execute("select My Song.wav")));
    TEST_ASSERT_EQUAL_STRING("my song.wav", pl->current().c_str());
}

static void order_commands() {
    pl->setPresetOrder({"c.wav"});
    TEST_ASSERT_TRUE(ok(cmd->execute("order preset")));
    TEST_ASSERT_EQUAL(Playlist::Order::Preset, pl->order());
    TEST_ASSERT_EQUAL_STRING("c.wav", pl->at(0).c_str());
    TEST_ASSERT_TRUE(ok(cmd->execute("order shuffle")));
    TEST_ASSERT_EQUAL(Playlist::Order::Shuffled, pl->order());
    TEST_ASSERT_TRUE(ok(cmd->execute("order alpha")));
    TEST_ASSERT_EQUAL(Playlist::Order::Alphabetical, pl->order());
    TEST_ASSERT_TRUE(err(cmd->execute("order backwards")));
}

static void skip_commands() {
    cmd->execute("play");

    fb->dur = 600000;

    cmd->execute("fwd");
    TEST_ASSERT_EQUAL_UINT32(10000, fb->pos);
    cmd->execute("skip up");
    cmd->execute("fwd");
    TEST_ASSERT_EQUAL_UINT32(25000, fb->pos);
    cmd->execute("back");
    TEST_ASSERT_EQUAL_UINT32(10000, fb->pos);
    cmd->execute("skip set 30");
    cmd->execute("skip reset");
    TEST_ASSERT_EQUAL_FLOAT(10, ctl->setting(Setting::Skip).value());
}

static void setting_commands_cover_every_operation() {
    TEST_ASSERT_TRUE(ok(cmd->execute("vol up")));
    TEST_ASSERT_EQUAL_FLOAT(30, fb->volume);
    cmd->execute("vol down");
    TEST_ASSERT_EQUAL_FLOAT(25, fb->volume);
    cmd->execute("volume set 60");
    TEST_ASSERT_EQUAL_FLOAT(60, fb->volume);
    cmd->execute("vol 40"); // shorthand for set
    TEST_ASSERT_EQUAL_FLOAT(40, fb->volume);
    cmd->execute("vol max 80");
    cmd->execute("vol min 10");
    cmd->execute("vol step 10");
    cmd->execute("vol default 50");

    const Adjustable& v = ctl->setting(Setting::Volume);

    TEST_ASSERT_EQUAL_FLOAT(80, v.max());
    TEST_ASSERT_EQUAL_FLOAT(10, v.min());
    TEST_ASSERT_EQUAL_FLOAT(10, v.step());
    TEST_ASSERT_EQUAL_FLOAT(50, v.defaultValue());
    cmd->execute("vol reset");
    TEST_ASSERT_EQUAL_FLOAT(50, fb->volume);
    TEST_ASSERT_TRUE(err(cmd->execute("vol min 90"))); // above max

    cmd->execute("speed up");
    TEST_ASSERT_EQUAL_FLOAT(1.1f, fb->speed);
    cmd->execute("speed set 0.75");
    TEST_ASSERT_EQUAL_FLOAT(0.75f, fb->speed);
    cmd->execute("speed reset");
    TEST_ASSERT_EQUAL_FLOAT(1.0f, fb->speed);
}

static void setting_reply_shows_the_full_range() {
    std::string r = cmd->execute("vol");

    TEST_ASSERT_TRUE(ok(r));
    TEST_ASSERT_TRUE(has(r, "volume 25"));
    TEST_ASSERT_TRUE(has(r, "max 100"));
}

static void completion_mode_commands() {
    TEST_ASSERT_TRUE(ok(cmd->execute("mode loop")));
    TEST_ASSERT_EQUAL(CompletionMode::LoopForever, ctl->completionMode());
    TEST_ASSERT_TRUE(ok(cmd->execute("mode loop 3")));
    TEST_ASSERT_EQUAL(CompletionMode::LoopCount, ctl->completionMode());
    TEST_ASSERT_EQUAL_UINT32(3, ctl->loopCount());
    TEST_ASSERT_TRUE(ok(cmd->execute("mode next")));
    TEST_ASSERT_EQUAL(CompletionMode::Next, ctl->completionMode());
    TEST_ASSERT_TRUE(ok(cmd->execute("mode stop")));
    TEST_ASSERT_EQUAL(CompletionMode::Stop, ctl->completionMode());
    TEST_ASSERT_TRUE(err(cmd->execute("mode loop zero")));
    TEST_ASSERT_TRUE(ok(cmd->execute("wrap off")));
    TEST_ASSERT_FALSE(ctl->wrapPlaylist());
    TEST_ASSERT_TRUE(ok(cmd->execute("volreset on")));
    TEST_ASSERT_TRUE(ctl->resetVolumeOnComplete());
    TEST_ASSERT_TRUE(err(cmd->execute("wrap maybe")));
}

static void list_marks_the_current_track() {
    cmd->execute("select 2");

    std::string r = cmd->execute("list");

    TEST_ASSERT_TRUE(has(r, "1  a.wav"));
    TEST_ASSERT_TRUE(has(r, "> 2  b.wav"));
    TEST_ASSERT_TRUE(has(r, "3  c.wav"));
}

static void status_reports_state_track_and_settings() {
    cmd->execute("play");

    std::string r = cmd->execute("status");

    TEST_ASSERT_TRUE(has(r, "playing"));
    TEST_ASSERT_TRUE(has(r, "a.wav"));
    TEST_ASSERT_TRUE(has(r, "volume 25"));
    TEST_ASSERT_TRUE(has(r, "speed 1"));
    TEST_ASSERT_TRUE(has(r, "mode stop"));
}

static void help_lists_commands() {
    std::string r = cmd->execute("help");

    TEST_ASSERT_TRUE(has(r, "play"));
    TEST_ASSERT_TRUE(has(r, "mode"));
}

// The Peripheral board has no buttons: no panel is given to the console.
static void help_without_buttons_leaves_out_button_commands() {
    std::string r = cmd->execute("help");

    TEST_ASSERT_TRUE(has(r, "version | ping"));
    TEST_ASSERT_FALSE(has(r, "led <buttons>"));
    TEST_ASSERT_FALSE(has(r, "patterns"));
}

static void button_commands_without_buttons_report_an_error() {
    const char* verbs[] = {"buttons", "led all on", "leds", "patterns", "pattern pulse"};

    for (const char* v : verbs)
        TEST_ASSERT_EQUAL_STRING("error: this board has no buttons", cmd->execute(v).c_str());
}

static void version_command_reports_the_firmware_version() {
    TEST_ASSERT_EQUAL_STRING("ok: version dev", cmd->execute("version").c_str());
    cmd->setVersion("1.2.3");
    TEST_ASSERT_EQUAL_STRING("ok: version 1.2.3", cmd->execute("VERSION").c_str());
}

static void ping_answers_pong() { TEST_ASSERT_EQUAL_STRING("ok: pong", cmd->execute("ping").c_str()); }

static void output_layout_command() {
    TEST_ASSERT_EQUAL_STRING("ok: output stereo", cmd->execute("output").c_str());
    TEST_ASSERT_EQUAL_STRING("ok: output mono", cmd->execute("output MONO").c_str());
    TEST_ASSERT_EQUAL(Layout::Mono, fb->layout);
    TEST_ASSERT_EQUAL(Layout::Mono, ctl->layout());
    TEST_ASSERT_TRUE(cmd->execute("status").find("output mono") != std::string::npos);
    TEST_ASSERT_TRUE(err(cmd->execute("output 5.1")));
    TEST_ASSERT_TRUE(err(cmd->execute("output mono stereo")));
    TEST_ASSERT_TRUE(cmd->execute("help").find("output mono|stereo") != std::string::npos);
}

static void unplayable_tracks_are_explained() {
    fb->unplayable = {"a.wav"};

    TEST_ASSERT_EQUAL_STRING("ok: playing b.wav (skipped: E203 unsupported WAV format: a.wav)",
                             cmd->execute("play").c_str());
    TEST_ASSERT_EQUAL_STRING("error: E203 unsupported WAV format: a.wav", cmd->execute("select 1").c_str());
    TEST_ASSERT_EQUAL_STRING("ok: idle b.wav", cmd->execute("select 2").c_str()); // stale error not repeated
}

static void track_command_shows_details() {
    TrackSettingsMap m;
    std::vector<Error> e;

    parseTrackSettings("[b.wav]\nvolume_default = 40\n", m, e);
    pl->setTrackSettings(m);
    pl->setTrackLength("b.wav", 125000);
    TEST_ASSERT_TRUE(err(cmd->execute("track")));

    const std::string r = cmd->execute("track 2");

    TEST_ASSERT_TRUE(ok(r));
    TEST_ASSERT_TRUE(has(r, "2 b.wav | length 2:05 | index 2 | overrides volume default 40"));
    TEST_ASSERT_TRUE(has(cmd->execute("track C.WAV"), "length unknown"));
    TEST_ASSERT_TRUE(err(cmd->execute("track 9")));
    TEST_ASSERT_TRUE(has(cmd->execute("list"), "2  b.wav  2:05"));
}

static void playlist_commands_need_a_library() {
    TEST_ASSERT_TRUE(err(cmd->execute("playlists")));
    TEST_ASSERT_TRUE(err(cmd->execute("playlist 1")));
}

static void playlist_commands_list_and_switch() {
    Library lib;

    lib.load({"a.wav", "b.wav", "c.wav"}, {{"party.m3u", "c.wav\na.wav\n"}});

    PlayerController player(*fb, lib.at(0), [](uint32_t) { return 0u; });
    CommandProcessor c(player, [](uint32_t) { return 0u; }, nullptr, &lib);
    const std::string list = c.execute("playlists");

    TEST_ASSERT_TRUE(has(list, "ok: 2 playlists"));
    TEST_ASSERT_TRUE(has(list, "> 0  all (3 tracks, order alpha"));
    TEST_ASSERT_TRUE(has(list, "  1  party (2 tracks, order preset)"));
    c.execute("play");

    const std::string r = c.execute("playlist party");

    TEST_ASSERT_TRUE(has(r, "ok: playing c.wav (playlist 1 party)"));
    TEST_ASSERT_TRUE(has(c.execute("playlist"), "ok: playlist 1 party"));
    TEST_ASSERT_TRUE(err(c.execute("playlist rock")));
}

static void errors_command_lists_and_clears() {
    TEST_ASSERT_TRUE(err(cmd->execute("errors")));

    ErrorLog log;

    cmd->setErrorLog(&log);
    TEST_ASSERT_EQUAL_STRING("ok: 0 errors", cmd->execute("errors").c_str());
    log.record(Error(ErrorCode::NotWav, "x.wav"), 12500);
    TEST_ASSERT_EQUAL_STRING("ok: 1 errors\n  12.5 s  E201 not a WAV file: x.wav", cmd->execute("errors").c_str());
    TEST_ASSERT_EQUAL_STRING("ok: errors cleared", cmd->execute("errors clear").c_str());
    TEST_ASSERT_EQUAL(0, log.total());
    cmd->setErrorLog(nullptr);
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(playback_commands);
    RUN_TEST(commands_are_case_and_space_insensitive);
    RUN_TEST(unknown_or_impossible_commands_report_errors);
    RUN_TEST(track_command_shows_details);
    RUN_TEST(playlist_commands_need_a_library);
    RUN_TEST(playlist_commands_list_and_switch);
    RUN_TEST(empty_line_is_ignored);
    RUN_TEST(track_navigation_commands);
    RUN_TEST(select_accepts_names_with_spaces);
    RUN_TEST(order_commands);
    RUN_TEST(skip_commands);
    RUN_TEST(setting_commands_cover_every_operation);
    RUN_TEST(setting_reply_shows_the_full_range);
    RUN_TEST(completion_mode_commands);
    RUN_TEST(list_marks_the_current_track);
    RUN_TEST(status_reports_state_track_and_settings);
    RUN_TEST(help_lists_commands);
    RUN_TEST(help_without_buttons_leaves_out_button_commands);
    RUN_TEST(button_commands_without_buttons_report_an_error);
    RUN_TEST(version_command_reports_the_firmware_version);
    RUN_TEST(ping_answers_pong);
    RUN_TEST(output_layout_command);
    RUN_TEST(unplayable_tracks_are_explained);
    RUN_TEST(errors_command_lists_and_clears);

    return UNITY_END();
}
