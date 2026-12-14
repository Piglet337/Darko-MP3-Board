// test_main.cpp

/* Track objects: name, length, alphabetical index, per-track setting overrides (tracks.ini) and how the
 * player applies them. */

#include <unity.h>

#include <cstring>

#include "../support/fake_backend.h"
#include "player_controller.h"
#include "track.h"

using namespace darko;

void setUp() {}
void tearDown() {}

// ---- tracks.ini ------------------------------------------------------------

static void parses_track_settings_file() {
    TrackSettingsMap m;
    std::vector<Error> err;
    const std::string text = "# per-track settings\n"
                             "[Loud Song.wav]\n"
                             "volume_default = 40\n"
                             "volume_max = 80\n"
                             "volume_increment = 2\n"
                             "\n"
                             "; another comment\n"
                             "[slow.wav]\r\n"
                             "speed_default=0.8\r\n"
                             "skip_step = 15\r\n"
                             "speed_min = 0.5\n";

    TEST_ASSERT_TRUE(parseTrackSettings(text, m, err));
    TEST_ASSERT_TRUE(err.empty());
    TEST_ASSERT_EQUAL(2, m.size());

    const TrackSettings& loud = m.at("loud song.wav"); // keys are lower case

    TEST_ASSERT_TRUE(loud.volume.defaultValue.has);
    TEST_ASSERT_EQUAL_FLOAT(40, loud.volume.defaultValue.value);
    TEST_ASSERT_EQUAL_FLOAT(80, loud.volume.max.value);
    TEST_ASSERT_EQUAL_FLOAT(2, loud.volume.step.value);
    TEST_ASSERT_FALSE(loud.volume.min.has);
    TEST_ASSERT_FALSE(loud.speed.any());

    const TrackSettings& slow = m.at("slow.wav");

    TEST_ASSERT_EQUAL_FLOAT(0.8f, slow.speed.defaultValue.value);
    TEST_ASSERT_EQUAL_FLOAT(0.5f, slow.speed.min.value);
    TEST_ASSERT_EQUAL_FLOAT(15, slow.skip.step.value);
    TEST_ASSERT_TRUE(slow.any());
}

static void step_increment_and_interval_are_the_same_key() {
    TrackSettingsMap m;
    std::vector<Error> err;

    TEST_ASSERT_TRUE(parseTrackSettings("[a.wav]\nvolume_step = 1\n[b.wav]\nvolume_interval = 3\n", m, err));
    TEST_ASSERT_EQUAL_FLOAT(1, m.at("a.wav").volume.step.value);
    TEST_ASSERT_EQUAL_FLOAT(3, m.at("b.wav").volume.step.value);
}

static void bad_lines_are_reported_and_the_rest_is_kept() {
    TrackSettingsMap m;
    std::vector<Error> err;
    const std::string text = "volume_max = 50\n"   // 1: before any [track]
                             "[a.wav]\n"           // 2
                             "volume_max = 90\n"   // 3: ok
                             "loudness = 3\n"      // 4: unknown key
                             "volume_min = lots\n" // 5: not a number
                             "just words\n";       // 6: no '='

    TEST_ASSERT_FALSE(parseTrackSettings(text, m, err));
    TEST_ASSERT_EQUAL_FLOAT(90, m.at("a.wav").volume.max.value);
    TEST_ASSERT_FALSE(m.at("a.wav").volume.min.has);
    TEST_ASSERT_EQUAL(4, err.size());
    TEST_ASSERT_EQUAL(ErrorCode::SettingBeforeTrack, err[0].code());
    TEST_ASSERT_EQUAL_STRING("E303 unknown setting: line 4: loudness", err[1].describe().c_str());
    TEST_ASSERT_EQUAL(ErrorCode::SettingNotNumber, err[2].code());
    TEST_ASSERT_EQUAL_STRING("line 5: volume_min", err[2].detail().c_str());
    TEST_ASSERT_EQUAL(ErrorCode::SettingsSyntax, err[3].code());
    TEST_ASSERT_EQUAL_STRING("line 6: just words", err[3].detail().c_str());
}

static void describes_overrides() {
    TrackSettings s;

    TEST_ASSERT_EQUAL_STRING("none", describeOverrides(s).c_str());

    s.volume.defaultValue = 40;
    s.volume.max = 80;
    s.skip.step = 15;

    TEST_ASSERT_EQUAL_STRING("volume max 80 default 40, skip step 15", describeOverrides(s).c_str());
}

// ---- Track objects in the playlist ----------------------------------------

static void tracks_have_name_and_alphabetical_index() {
    Playlist p;

    p.setTracks({"c.wav", "A.wav", "b.wav"});
    p.setPresetOrder({"c.wav", "a.wav"});
    p.setOrder(Playlist::Order::Preset);
    // play order is c, a, b; index stays alphabetical
    TEST_ASSERT_EQUAL_STRING("c.wav", p.track(0).name.c_str());
    TEST_ASSERT_EQUAL(2, p.track(0).index);
    TEST_ASSERT_EQUAL(0, p.track(1).index);
    TEST_ASSERT_EQUAL(1, p.track(2).index);
    TEST_ASSERT_EQUAL(0, p.track(0).lengthMs); // unknown until read
    TEST_ASSERT_NULL(p.currentTrack());
    p.select(1);
    TEST_ASSERT_EQUAL_STRING("A.wav", p.currentTrack()->name.c_str());
}

static void track_length_is_set_by_name() {
    Playlist p;

    p.setTracks({"a.wav", "b.wav"});
    TEST_ASSERT_TRUE(p.setTrackLength("B.WAV", 61000));
    TEST_ASSERT_FALSE(p.setTrackLength("missing.wav", 5));
    TEST_ASSERT_EQUAL(61000, p.track(1).lengthMs);
    p.setTracks({"a.wav", "b.wav", "c.wav"}); // rescan keeps known lengths
    TEST_ASSERT_EQUAL(61000, p.track(1).lengthMs);
}

static void track_settings_attach_by_name_and_survive_rescan() {
    Playlist p;
    TrackSettingsMap m;
    std::vector<Error> err;

    parseTrackSettings("[B.wav]\nvolume_default = 40\n[gone.wav]\nvolume_default = 1\n", m, err);
    p.setTracks({"a.wav", "b.wav"});
    p.setTrackSettings(m);
    TEST_ASSERT_FALSE(p.track(0).settings.any());
    TEST_ASSERT_EQUAL_FLOAT(40, p.track(1).settings.volume.defaultValue.value);
    p.setTracks({"b.wav", "c.wav"});
    TEST_ASSERT_EQUAL_FLOAT(40, p.track(0).settings.volume.defaultValue.value);
    TEST_ASSERT_FALSE(p.track(1).settings.any());
}

// ---- The player applies the current track's overrides -----------------------

static FakeBackend* fb;
static Playlist* pl;
static PlayerController* ctl;

static void makePlayer(const char* ini) {
    fb = new FakeBackend();
    pl = new Playlist();

    pl->setTracks({"a.wav", "b.wav", "c.wav"});

    TrackSettingsMap m;
    std::vector<Error> err;

    parseTrackSettings(ini, m, err);
    pl->setTrackSettings(m);

    ctl = new PlayerController(*fb, *pl, [](uint32_t) { return 0u; }); // volume 0-100 step 5 default 25
}

static void freePlayer() {
    delete ctl;
    delete pl;
    delete fb;
}

static void track_default_volume_applies_while_it_plays() {
    makePlayer("[b.wav]\nvolume_default = 60\n");
    ctl->adjust(Setting::Volume, Adjust::Set, 30);
    ctl->start(); // a.wav: listener's volume
    TEST_ASSERT_EQUAL_FLOAT(30, fb->volume);
    ctl->next(); // b.wav: its own default
    TEST_ASSERT_EQUAL_FLOAT(60, fb->volume);
    TEST_ASSERT_EQUAL_FLOAT(60, ctl->setting(Setting::Volume).defaultValue());
    ctl->adjust(Setting::Volume, Adjust::Up);
    TEST_ASSERT_EQUAL_FLOAT(65, fb->volume);
    ctl->next(); // c.wav: back to the listener's volume and default
    TEST_ASSERT_EQUAL_FLOAT(30, fb->volume);
    TEST_ASSERT_EQUAL_FLOAT(25, ctl->setting(Setting::Volume).defaultValue());
    freePlayer();
}

static void track_range_and_step_override_the_global_ones() {
    makePlayer("[b.wav]\nvolume_max = 50\nvolume_step = 2\n");
    ctl->adjust(Setting::Volume, Adjust::Set, 80);
    ctl->start();
    ctl->next(); // b.wav: 80 is above its max
    TEST_ASSERT_EQUAL_FLOAT(50, fb->volume);
    TEST_ASSERT_EQUAL_FLOAT(50, ctl->setting(Setting::Volume).max());
    ctl->adjust(Setting::Volume, Adjust::Down);
    TEST_ASSERT_EQUAL_FLOAT(48, fb->volume);
    ctl->next(); // c.wav: global range again, listener's last volume
    TEST_ASSERT_EQUAL_FLOAT(100, ctl->setting(Setting::Volume).max());
    TEST_ASSERT_EQUAL_FLOAT(5, ctl->setting(Setting::Volume).step());
    TEST_ASSERT_EQUAL_FLOAT(48, fb->volume);
    freePlayer();
}

static void console_range_changes_keep_track_overrides() {
    makePlayer("[b.wav]\nvolume_max = 50\n");
    ctl->start();
    ctl->next();                                       // b.wav
    ctl->adjust(Setting::Volume, Adjust::SetStep, 10); // not overridden: global change
    ctl->adjust(Setting::Volume, Adjust::SetMax, 70);  // overridden: this play of b.wav only
    TEST_ASSERT_EQUAL_FLOAT(70, ctl->setting(Setting::Volume).max());
    ctl->next(); // c.wav
    TEST_ASSERT_EQUAL_FLOAT(10, ctl->setting(Setting::Volume).step());
    TEST_ASSERT_EQUAL_FLOAT(100, ctl->setting(Setting::Volume).max());
    ctl->previous(); // b.wav again: its override is back
    TEST_ASSERT_EQUAL_FLOAT(50, ctl->setting(Setting::Volume).max());
    TEST_ASSERT_EQUAL_FLOAT(10, ctl->setting(Setting::Volume).step());
    freePlayer();
}

static void speed_and_skip_overrides_apply_too() {
    makePlayer("[a.wav]\nspeed_default = 0.8\nskip_default = 30\n");
    ctl->start();
    TEST_ASSERT_EQUAL_FLOAT(0.8f, fb->speed);

    fb->dur = 120000;

    ctl->skipForward();
    TEST_ASSERT_EQUAL(30000, fb->seeks.back());
    ctl->next();
    TEST_ASSERT_EQUAL_FLOAT(1.0f, fb->speed);
    freePlayer();
}

static void opening_a_track_records_its_length() {
    makePlayer("");

    fb->dur = 90500;

    ctl->start();
    TEST_ASSERT_EQUAL(90500, pl->currentTrack()->lengthMs);
    freePlayer();
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(parses_track_settings_file);
    RUN_TEST(step_increment_and_interval_are_the_same_key);
    RUN_TEST(bad_lines_are_reported_and_the_rest_is_kept);
    RUN_TEST(describes_overrides);
    RUN_TEST(tracks_have_name_and_alphabetical_index);
    RUN_TEST(track_length_is_set_by_name);
    RUN_TEST(track_settings_attach_by_name_and_survive_rescan);
    RUN_TEST(track_default_volume_applies_while_it_plays);
    RUN_TEST(track_range_and_step_override_the_global_ones);
    RUN_TEST(console_range_changes_keep_track_overrides);
    RUN_TEST(speed_and_skip_overrides_apply_too);
    RUN_TEST(opening_a_track_records_its_length);

    return UNITY_END();
}
