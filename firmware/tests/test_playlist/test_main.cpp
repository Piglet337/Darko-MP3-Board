// test_main.cpp

// Track list: alphabetical order, preset order, navigation and random pick.

#include <unity.h>

#include "playlist.h"

using darko::Playlist;
using Names = std::vector<std::string>;

void setUp() {}
void tearDown() {}

// Deterministic "random": returns the queued values in turn (mod bound).
struct FakeRandom {
    explicit FakeRandom(std::vector<uint32_t> v) : values(std::move(v)) {}
    std::vector<uint32_t> values;
    size_t i = 0;
    darko::RandomFn fn() {
        return [this](uint32_t bound) { return values[i++ % values.size()] % bound; };
    }
};

static void keeps_only_wav_files_sorted_case_insensitively() {
    Playlist p;

    p.setTracks({"b.wav", "notes.txt", "A.WAV", "._a.wav", ".hidden.wav", "c.Wav", "firmware.bin"});
    TEST_ASSERT_EQUAL(3, p.size());
    TEST_ASSERT_EQUAL_STRING("A.WAV", p.at(0).c_str());
    TEST_ASSERT_EQUAL_STRING("b.wav", p.at(1).c_str());
    TEST_ASSERT_EQUAL_STRING("c.Wav", p.at(2).c_str());
}

static void ignores_other_audio_formats() {
    Playlist p;

    p.setTracks({"d.wav", "e.flac", "a.ogg", "b.mp3", "c.aiff", "h.raw", "f.WAVE"});
    TEST_ASSERT_EQUAL(2, p.size());
    TEST_ASSERT_EQUAL_STRING("d.wav", p.at(0).c_str());
    TEST_ASSERT_EQUAL_STRING("f.WAVE", p.at(1).c_str());
}

static void nothing_selected_until_asked() {
    Playlist p;

    p.setTracks({"a.wav"});
    TEST_ASSERT_EQUAL(-1, p.currentIndex());
    TEST_ASSERT_FALSE(p.hasCurrent());
}

static void empty_playlist_cannot_navigate() {
    Playlist p;

    TEST_ASSERT_TRUE(p.empty());
    TEST_ASSERT_FALSE(p.next(true));
    TEST_ASSERT_FALSE(p.previous(true));
    TEST_ASSERT_FALSE(p.select(0));
}

static void next_and_previous_walk_the_list() {
    Playlist p;

    p.setTracks({"a.wav", "b.wav", "c.wav"});
    TEST_ASSERT_TRUE(p.next(true)); // nothing selected -> first
    TEST_ASSERT_EQUAL_STRING("a.wav", p.current().c_str());
    p.next(true);
    p.next(true);
    TEST_ASSERT_EQUAL_STRING("c.wav", p.current().c_str());
    TEST_ASSERT_TRUE(p.previous(true));
    TEST_ASSERT_EQUAL_STRING("b.wav", p.current().c_str());
}

static void wraps_only_when_asked() {
    Playlist p;

    p.setTracks({"a.wav", "b.wav"});
    p.select(1);
    TEST_ASSERT_FALSE(p.next(false));
    TEST_ASSERT_EQUAL_STRING("b.wav", p.current().c_str());
    TEST_ASSERT_TRUE(p.next(true));
    TEST_ASSERT_EQUAL_STRING("a.wav", p.current().c_str());
    TEST_ASSERT_FALSE(p.previous(false));
    TEST_ASSERT_TRUE(p.previous(true));
    TEST_ASSERT_EQUAL_STRING("b.wav", p.current().c_str());
}

static void select_by_index_and_by_name() {
    Playlist p;

    p.setTracks({"a.wav", "b.wav", "c.wav"});
    TEST_ASSERT_TRUE(p.select(2));
    TEST_ASSERT_EQUAL_STRING("c.wav", p.current().c_str());
    TEST_ASSERT_FALSE(p.select(3));
    TEST_ASSERT_EQUAL_STRING("c.wav", p.current().c_str());
    TEST_ASSERT_TRUE(p.selectByName("B.WAV"));
    TEST_ASSERT_EQUAL(1, p.currentIndex());
    TEST_ASSERT_TRUE(p.selectByName("/a.wav")); // leading slash ok
    TEST_ASSERT_FALSE(p.selectByName("zzz.wav"));
}

static void preset_order_puts_listed_tracks_first_then_the_rest_alphabetically() {
    Playlist p;

    p.setTracks({"a.wav", "b.wav", "c.wav", "d.wav"});
    p.setPresetOrder({"c.wav", "missing.wav", "A.wav"});
    p.setOrder(Playlist::Order::Preset);
    TEST_ASSERT_EQUAL_STRING("c.wav", p.at(0).c_str());
    TEST_ASSERT_EQUAL_STRING("a.wav", p.at(1).c_str());
    TEST_ASSERT_EQUAL_STRING("b.wav", p.at(2).c_str());
    TEST_ASSERT_EQUAL_STRING("d.wav", p.at(3).c_str());
}

static void switching_order_keeps_the_current_track() {
    Playlist p;

    p.setTracks({"a.wav", "b.wav", "c.wav"});
    p.setPresetOrder({"c.wav", "b.wav", "a.wav"});
    p.selectByName("b.wav");
    p.setOrder(Playlist::Order::Preset);
    TEST_ASSERT_EQUAL_STRING("b.wav", p.current().c_str());
    p.next(false);
    TEST_ASSERT_EQUAL_STRING("a.wav", p.current().c_str());
    p.setOrder(Playlist::Order::Alphabetical);
    TEST_ASSERT_EQUAL_STRING("a.wav", p.current().c_str());
    TEST_ASSERT_EQUAL(0, p.currentIndex());
}

static void shuffle_order_is_a_permutation() {
    Playlist p;
    FakeRandom r{{2, 0, 1, 0}};

    p.setTracks({"a.wav", "b.wav", "c.wav", "d.wav"});
    p.shuffle(r.fn());
    TEST_ASSERT_EQUAL(Playlist::Order::Shuffled, p.order());

    std::vector<std::string> seen;

    for (size_t i = 0; i < p.size(); i++)
        seen.push_back(p.at(i));

    std::sort(seen.begin(), seen.end());
    TEST_ASSERT_TRUE((seen == Names{"a.wav", "b.wav", "c.wav", "d.wav"}));
}

static void select_random_picks_a_different_track() {
    Playlist p;
    FakeRandom r{{0, 0, 2}};

    p.setTracks({"a.wav", "b.wav", "c.wav"});
    p.select(0);
    TEST_ASSERT_TRUE(p.selectRandom(r.fn()));
    TEST_ASSERT_NOT_EQUAL(0, p.currentIndex());
}

static void select_random_with_one_track_selects_it() {
    Playlist p;
    FakeRandom r{{5}};

    p.setTracks({"only.wav"});
    TEST_ASSERT_TRUE(p.selectRandom(r.fn()));
    TEST_ASSERT_EQUAL_STRING("only.wav", p.current().c_str());
}

static void reloading_tracks_keeps_current_if_still_present() {
    Playlist p;

    p.setTracks({"a.wav", "b.wav"});
    p.selectByName("b.wav");
    p.setTracks({"0.wav", "b.wav", "z.wav"});
    TEST_ASSERT_EQUAL_STRING("b.wav", p.current().c_str());
    p.setTracks({"x.wav"});
    TEST_ASSERT_FALSE(p.hasCurrent());
}

static void parses_preset_order_file() {
    const char* text = "#EXTM3U\r\n"
                       "# Darko playlist\n"
                       "  /intro.wav  \n"
                       "\n"
                       "song two.wav\n";
    Names order = darko::parsePresetOrder(text);

    TEST_ASSERT_EQUAL(2, order.size());
    TEST_ASSERT_EQUAL_STRING("intro.wav", order[0].c_str());
    TEST_ASSERT_EQUAL_STRING("song two.wav", order[1].c_str());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(keeps_only_wav_files_sorted_case_insensitively);
    RUN_TEST(nothing_selected_until_asked);
    RUN_TEST(empty_playlist_cannot_navigate);
    RUN_TEST(next_and_previous_walk_the_list);
    RUN_TEST(wraps_only_when_asked);
    RUN_TEST(select_by_index_and_by_name);
    RUN_TEST(preset_order_puts_listed_tracks_first_then_the_rest_alphabetically);
    RUN_TEST(switching_order_keeps_the_current_track);
    RUN_TEST(shuffle_order_is_a_permutation);
    RUN_TEST(select_random_picks_a_different_track);
    RUN_TEST(select_random_with_one_track_selects_it);
    RUN_TEST(reloading_tracks_keeps_current_if_still_present);
    RUN_TEST(parses_preset_order_file);
    RUN_TEST(ignores_other_audio_formats);

    return UNITY_END();
}
