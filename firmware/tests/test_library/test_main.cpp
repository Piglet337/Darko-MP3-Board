// test_main.cpp

/* The playlist library (playlist 0 = every track, one playlist per .m3u file), switching playlists in the
 * player, and the player's current-info snapshot. */

#include <unity.h>

#include "../support/fake_backend.h"
#include "library.h"
#include "player_controller.h"

using namespace darko;

void setUp() {}
void tearDown() {}

static const std::vector<std::string> kFiles = {"c.wav", "a.wav", "b.wav", "party.m3u", "notes.txt"};

static Library loaded() {
    Library lib;

    lib.load(kFiles, {{"party.m3u", "# party\nc.wav\nmissing.wav\na.wav\n"}, {"Chill.m3u", "b.wav\n"}});

    return lib;
}

static void playlist_zero_has_every_track_alphabetically() {
    Library lib = loaded();

    TEST_ASSERT_EQUAL(3, lib.size());

    const Playlist& all = lib.at(0);

    TEST_ASSERT_EQUAL(0, all.id());
    TEST_ASSERT_EQUAL_STRING("all", all.name().c_str());
    TEST_ASSERT_EQUAL(3, all.size());
    TEST_ASSERT_EQUAL_STRING("a.wav", all.at(0).c_str());
    TEST_ASSERT_EQUAL(Playlist::Order::Alphabetical, all.order());
}

static void each_m3u_file_is_a_playlist_of_its_listed_tracks() {
    Library lib = loaded();
    // sorted by name: Chill, party
    const Playlist& chill = lib.at(1);
    const Playlist& party = lib.at(2);

    TEST_ASSERT_EQUAL(1, chill.id());
    TEST_ASSERT_EQUAL_STRING("Chill", chill.name().c_str());
    TEST_ASSERT_EQUAL(1, chill.size());
    TEST_ASSERT_EQUAL_STRING("party", party.name().c_str());
    TEST_ASSERT_EQUAL(2, party.size()); // missing.wav isn't on the card
    TEST_ASSERT_EQUAL(Playlist::Order::Preset, party.order());
    TEST_ASSERT_EQUAL_STRING("c.wav", party.at(0).c_str());
    TEST_ASSERT_EQUAL_STRING("a.wav", party.at(1).c_str());
    // track index is the position among all tracks, not within the playlist
    TEST_ASSERT_EQUAL(2, party.track(0).index);
    TEST_ASSERT_EQUAL(1, chill.track(0).index);
}

static void playlists_are_found_by_id_or_name() {
    Library lib = loaded();

    TEST_ASSERT_EQUAL(2, lib.find("party"));
    TEST_ASSERT_EQUAL(2, lib.find("PARTY.m3u"));
    TEST_ASSERT_EQUAL(1, lib.find("1"));
    TEST_ASSERT_EQUAL(0, lib.find("all"));
    TEST_ASSERT_EQUAL(-1, lib.find("3"));
    TEST_ASSERT_EQUAL(-1, lib.find("rock"));
}

static void track_settings_and_lengths_reach_every_playlist() {
    Library lib = loaded();
    TrackSettingsMap m;
    std::vector<Error> err;

    parseTrackSettings("[a.wav]\nvolume_default = 40\n", m, err);
    lib.setTrackSettings(m);
    lib.setTrackLength("a.wav", 5000);
    TEST_ASSERT_EQUAL_FLOAT(40, lib.at(0).track(0).settings.volume.defaultValue.value);
    TEST_ASSERT_EQUAL_FLOAT(40, lib.at(2).track(1).settings.volume.defaultValue.value);
    TEST_ASSERT_EQUAL(5000, lib.at(2).track(1).lengthMs);
    lib.load(kFiles, {}); // rescan keeps settings and lengths
    TEST_ASSERT_EQUAL_FLOAT(40, lib.at(0).track(0).settings.volume.defaultValue.value);
    TEST_ASSERT_EQUAL(5000, lib.at(0).track(0).lengthMs);
}

static void reload_keeps_playlist_zero_in_place() {
    Library lib = loaded();
    Playlist* before = &lib.at(0);

    lib.at(0).select(1);
    lib.load({"a.wav", "b.wav", "d.wav"}, {});
    TEST_ASSERT_EQUAL_PTR(before, &lib.at(0));
    TEST_ASSERT_EQUAL(1, lib.size());
    TEST_ASSERT_EQUAL_STRING("b.wav", lib.at(0).current().c_str());
}

// ---- Switching playlists in the player ---------------------------------------

static void switching_playlist_while_playing_starts_the_new_one() {
    Library lib = loaded();
    FakeBackend fb;
    PlayerController ctl(fb, lib.at(0), [](uint32_t) { return 0u; });

    ctl.start();
    TEST_ASSERT_EQUAL_STRING("a.wav", fb.opened.back().c_str());
    TEST_ASSERT_TRUE(ctl.setPlaylist(lib.at(2)));
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl.state());
    TEST_ASSERT_EQUAL_STRING("c.wav", fb.opened.back().c_str());
    TEST_ASSERT_EQUAL(2, ctl.playlist().id());
}

static void switching_playlist_while_idle_only_selects_it() {
    Library lib = loaded();
    FakeBackend fb;
    PlayerController ctl(fb, lib.at(0), [](uint32_t) { return 0u; });

    TEST_ASSERT_TRUE(ctl.setPlaylist(lib.at(1)));
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl.state());
    TEST_ASSERT_TRUE(fb.opened.empty());
    ctl.start();
    TEST_ASSERT_EQUAL_STRING("b.wav", fb.opened.back().c_str());
}

// ---- Player info -------------------------------------------------------------

static void player_info_holds_the_current_state() {
    Library lib = loaded();
    FakeBackend fb;
    PlayerController ctl(fb, lib.at(2), [](uint32_t) { return 0u; });
    PlayerInfo idle = ctl.info();

    TEST_ASSERT_EQUAL(PlayState::Idle, idle.state);
    TEST_ASSERT_FALSE(idle.hasTrack);

    fb.dur = 60000;

    ctl.setCompletion(CompletionMode::LoopCount, 3);
    ctl.adjust(Setting::Speed, Adjust::Set, 1.5f);
    ctl.start();

    fb.pos = 1500;
    PlayerInfo now = ctl.info();

    TEST_ASSERT_EQUAL(PlayState::Playing, now.state);
    TEST_ASSERT_TRUE(now.hasTrack);
    TEST_ASSERT_EQUAL_STRING("c.wav", now.track.name.c_str());
    TEST_ASSERT_EQUAL(60000, now.track.lengthMs);
    TEST_ASSERT_EQUAL(0, now.trackPosition);
    TEST_ASSERT_EQUAL(2, now.playlistId);
    TEST_ASSERT_EQUAL_STRING("party", now.playlistName.c_str());
    TEST_ASSERT_EQUAL(1500, now.positionMs);
    TEST_ASSERT_EQUAL_FLOAT(1.5f, now.speed);
    TEST_ASSERT_EQUAL_FLOAT(25, now.volume);
    TEST_ASSERT_EQUAL_FLOAT(10, now.skip);
    TEST_ASSERT_EQUAL(CompletionMode::LoopCount, now.loopType);
    TEST_ASSERT_EQUAL(3, now.loopCount);
    TEST_ASSERT_EQUAL(1, now.playNumber);
    TEST_ASSERT_EQUAL(Layout::Stereo, now.output);
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(playlist_zero_has_every_track_alphabetically);
    RUN_TEST(each_m3u_file_is_a_playlist_of_its_listed_tracks);
    RUN_TEST(playlists_are_found_by_id_or_name);
    RUN_TEST(track_settings_and_lengths_reach_every_playlist);
    RUN_TEST(reload_keeps_playlist_zero_in_place);
    RUN_TEST(switching_playlist_while_playing_starts_the_new_one);
    RUN_TEST(switching_playlist_while_idle_only_selects_it);
    RUN_TEST(player_info_holds_the_current_state);

    return UNITY_END();
}
