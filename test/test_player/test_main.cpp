// test_main.cpp

// Player controller: playback, navigation, adjustments and completion modes.

#include <unity.h>

#include "../support/fake_backend.h"
#include "player_controller.h"

using namespace darko;

static FakeBackend* fb;
static Playlist* pl;
static PlayerController* ctl;
static std::vector<uint32_t> randoms;

void setUp() {
    fb = new FakeBackend();
    pl = new Playlist();

    pl->setTracks({"a.wav", "b.wav", "c.wav"});

    randoms = {0};
    ctl = new PlayerController(*fb, *pl, [](uint32_t bound) { return randoms.front() % bound; });
}

void tearDown() {
    delete ctl;
    delete pl;
    delete fb;
}

static void finishTrack() {
    fb->ended = true;

    ctl->update();
}

static const char* lastOpened() { return fb->opened.empty() ? "" : fb->opened.back().c_str(); }

// ---- Playback -------------------------------------------------------------

static void start_with_empty_playlist_fails() {
    pl->setTracks({});
    TEST_ASSERT_FALSE(ctl->start());
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
}

static void start_plays_first_track_with_current_volume_and_speed() {
    TEST_ASSERT_TRUE(ctl->start());
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
    TEST_ASSERT_EQUAL_STRING("a.wav", lastOpened());
    TEST_ASSERT_EQUAL_FLOAT(25, fb->volume);
    TEST_ASSERT_EQUAL_FLOAT(1.0f, fb->speed);
}

static void start_while_playing_does_not_reopen() {
    ctl->start();
    ctl->start();
    TEST_ASSERT_EQUAL(1, fb->opened.size());
}

static void failed_open_stays_idle() {
    fb->openOk = false;

    TEST_ASSERT_FALSE(ctl->start());
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
}

static void start_skips_unplayable_tracks_and_reports_them() {
    fb->unplayable = {"a.wav"};

    TEST_ASSERT_TRUE(ctl->start());
    TEST_ASSERT_EQUAL_STRING("b.wav", lastOpened());
    TEST_ASSERT_EQUAL_STRING("E203 unsupported WAV format: a.wav", ctl->lastError().describe().c_str());
}

static void next_and_previous_skip_unplayable_tracks_in_their_direction() {
    fb->unplayable = {"b.wav"};

    ctl->start(); // a
    TEST_ASSERT_TRUE(ctl->next());
    TEST_ASSERT_EQUAL_STRING("c.wav", lastOpened());
    TEST_ASSERT_TRUE(ctl->previous());
    TEST_ASSERT_EQUAL_STRING("a.wav", lastOpened());
}

static void explicitly_selected_unplayable_track_is_not_skipped() {
    fb->unplayable = {"b.wav"};

    ctl->start();
    TEST_ASSERT_FALSE(ctl->select(1));
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
    TEST_ASSERT_EQUAL_STRING("b.wav", pl->current().c_str());
    TEST_ASSERT_EQUAL_STRING("E203 unsupported WAV format: b.wav", ctl->lastError().describe().c_str());
}

static void gives_up_when_nothing_is_playable() {
    fb->unplayable = {"a.wav", "b.wav", "c.wav"};

    TEST_ASSERT_FALSE(ctl->start());
    TEST_ASSERT_EQUAL(3, fb->opened.size());
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
}

static void completion_next_skips_unplayable_tracks() {
    fb->unplayable = {"b.wav"};

    ctl->setCompletion(CompletionMode::Next);
    ctl->start();
    finishTrack();
    TEST_ASSERT_EQUAL_STRING("c.wav", lastOpened());
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
}

static void pause_and_resume() {
    ctl->start();
    TEST_ASSERT_TRUE(ctl->pause());
    TEST_ASSERT_EQUAL(PlayState::Paused, ctl->state());
    TEST_ASSERT_TRUE(fb->paused);
    TEST_ASSERT_TRUE(ctl->resume());
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
    TEST_ASSERT_FALSE(fb->paused);
}

static void pause_and_resume_only_from_the_right_state() {
    TEST_ASSERT_FALSE(ctl->pause());
    TEST_ASSERT_FALSE(ctl->resume());
    ctl->start();
    TEST_ASSERT_FALSE(ctl->resume());
}

static void start_while_paused_resumes_without_reopening() {
    ctl->start();
    ctl->pause();
    TEST_ASSERT_TRUE(ctl->start());
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
    TEST_ASSERT_EQUAL(1, fb->opened.size());
}

static void toggle_pause_flips_between_playing_and_paused() {
    ctl->start();
    ctl->togglePause();
    TEST_ASSERT_EQUAL(PlayState::Paused, ctl->state());
    ctl->togglePause();
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
}

static void restart_reopens_current_track() {
    ctl->start();
    ctl->next();

    fb->pos = 5000;

    TEST_ASSERT_TRUE(ctl->restart());
    TEST_ASSERT_EQUAL_STRING("b.wav", lastOpened());
    TEST_ASSERT_EQUAL_UINT32(0, fb->pos);
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
}

static void restart_from_idle_plays_selected_track() {
    pl->select(2);
    TEST_ASSERT_TRUE(ctl->restart());
    TEST_ASSERT_EQUAL_STRING("c.wav", lastOpened());
}

static void stop_closes_and_keeps_selection() {
    ctl->start();
    ctl->next();
    ctl->stop();
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
    TEST_ASSERT_TRUE(fb->closes > 0);
    TEST_ASSERT_EQUAL_STRING("b.wav", pl->current().c_str());
}

// ---- Inter-track navigation ----------------------------------------------

static void next_while_playing_plays_next_track() {
    ctl->start();
    TEST_ASSERT_TRUE(ctl->next());
    TEST_ASSERT_EQUAL_STRING("b.wav", lastOpened());
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
}

static void next_while_idle_only_moves_selection() {
    pl->select(0);
    TEST_ASSERT_TRUE(ctl->next());
    TEST_ASSERT_EQUAL_STRING("b.wav", pl->current().c_str());
    TEST_ASSERT_EQUAL(0, fb->opened.size());
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
}

static void next_while_paused_plays_next_track() {
    ctl->start();
    ctl->pause();
    ctl->next();
    TEST_ASSERT_EQUAL_STRING("b.wav", lastOpened());
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
}

static void manual_next_and_previous_wrap() {
    pl->select(2);
    ctl->next();
    TEST_ASSERT_EQUAL_STRING("a.wav", pl->current().c_str());
    ctl->previous();
    TEST_ASSERT_EQUAL_STRING("c.wav", pl->current().c_str());
}

static void select_picks_track_from_playlist() {
    ctl->start();
    TEST_ASSERT_TRUE(ctl->select(2));
    TEST_ASSERT_EQUAL_STRING("c.wav", lastOpened());
    TEST_ASSERT_FALSE(ctl->select(9));
    TEST_ASSERT_TRUE(ctl->selectByName("B.wav"));
    TEST_ASSERT_EQUAL_STRING("b.wav", lastOpened());
}

static void select_random_uses_random_source() {
    ctl->start(); // a.wav

    randoms = {1}; // among {b, c} -> c

    TEST_ASSERT_TRUE(ctl->selectRandom());
    TEST_ASSERT_EQUAL_STRING("c.wav", lastOpened());
}

// ---- Intra-track navigation ----------------------------------------------

static void skip_forward_and_backward_by_skip_amount() {
    ctl->start();

    fb->dur = 60000;
    fb->pos = 20000;

    TEST_ASSERT_TRUE(ctl->skipForward());
    TEST_ASSERT_EQUAL_UINT32(30000, fb->pos); // default skip 10 s
    TEST_ASSERT_TRUE(ctl->skipBackward());
    TEST_ASSERT_EQUAL_UINT32(20000, fb->pos);
}

static void skip_backward_stops_at_start() {
    ctl->start();

    fb->pos = 4000;

    ctl->skipBackward();
    TEST_ASSERT_EQUAL_UINT32(0, fb->pos);
}

static void skip_forward_past_end_completes_track() {
    ctl->setCompletion(CompletionMode::Stop);
    ctl->start();

    fb->dur = 15000;
    fb->pos = 10000;

    ctl->skipForward();
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
}

static void skip_when_idle_fails() {
    TEST_ASSERT_FALSE(ctl->skipForward());
    TEST_ASSERT_FALSE(ctl->skipBackward());
}

static void skip_while_paused_stays_paused() {
    ctl->start();

    fb->dur = 60000;

    ctl->pause();
    ctl->skipForward();
    TEST_ASSERT_EQUAL(PlayState::Paused, ctl->state());
    TEST_ASSERT_EQUAL_UINT32(10000, fb->pos);
}

static void skip_amount_can_be_adjusted() {
    ctl->start();

    fb->dur = 600000;

    ctl->adjust(Setting::Skip, Adjust::Up); // 10 -> 15
    ctl->skipForward();
    TEST_ASSERT_EQUAL_UINT32(15000, fb->pos);
    ctl->adjust(Setting::Skip, Adjust::Set, 30);
    ctl->skipForward();
    TEST_ASSERT_EQUAL_UINT32(45000, fb->pos);
    ctl->adjust(Setting::Skip, Adjust::Reset);
    ctl->skipForward();
    TEST_ASSERT_EQUAL_UINT32(55000, fb->pos);
}

// ---- Adjustments ----------------------------------------------------------

static void volume_changes_apply_immediately() {
    ctl->adjust(Setting::Volume, Adjust::Up);
    TEST_ASSERT_EQUAL_FLOAT(30, fb->volume);
    ctl->adjust(Setting::Volume, Adjust::Down);
    ctl->adjust(Setting::Volume, Adjust::Down);
    TEST_ASSERT_EQUAL_FLOAT(20, fb->volume);
    ctl->adjust(Setting::Volume, Adjust::Set, 80);
    TEST_ASSERT_EQUAL_FLOAT(80, fb->volume);
    ctl->adjust(Setting::Volume, Adjust::SetMax, 60);
    TEST_ASSERT_EQUAL_FLOAT(60, fb->volume);
    ctl->adjust(Setting::Volume, Adjust::Reset);
    TEST_ASSERT_EQUAL_FLOAT(25, fb->volume);
}

static void adjust_reports_invalid_changes() {
    TEST_ASSERT_FALSE(ctl->adjust(Setting::Volume, Adjust::SetStep, 0));
    TEST_ASSERT_FALSE(ctl->adjust(Setting::Volume, Adjust::SetMin, 1000));
    TEST_ASSERT_TRUE(ctl->adjust(Setting::Volume, Adjust::SetDefault, 40));
    TEST_ASSERT_EQUAL_FLOAT(40, ctl->setting(Setting::Volume).defaultValue());
}

static void speed_changes_apply_immediately() {
    ctl->start();
    ctl->adjust(Setting::Speed, Adjust::Up);
    TEST_ASSERT_EQUAL_FLOAT(1.1f, fb->speed);
    ctl->adjust(Setting::Speed, Adjust::SetStep, 0.25f);
    ctl->adjust(Setting::Speed, Adjust::Down);
    TEST_ASSERT_EQUAL_FLOAT(0.85f, fb->speed);
    ctl->adjust(Setting::Speed, Adjust::Reset);
    TEST_ASSERT_EQUAL_FLOAT(1.0f, fb->speed);
}

// ---- Completion modes -----------------------------------------------------

static void completion_stop_returns_to_idle() {
    ctl->setCompletion(CompletionMode::Stop);
    ctl->start();
    finishTrack();
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
    TEST_ASSERT_EQUAL(1, fb->opened.size());
}

static void completion_loop_forever_replays_until_stopped() {
    ctl->setCompletion(CompletionMode::LoopForever);
    ctl->start();

    for (int i = 0; i < 5; i++)
        finishTrack();

    TEST_ASSERT_EQUAL(6, fb->opened.size());
    TEST_ASSERT_EQUAL_STRING("a.wav", lastOpened());
    ctl->stop();
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
}

static void completion_loop_count_plays_the_track_n_times() {
    ctl->setCompletion(CompletionMode::LoopCount, 3);
    ctl->start();
    finishTrack();
    finishTrack();
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
    finishTrack();
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
    TEST_ASSERT_EQUAL(3, fb->opened.size());
}

static void loop_count_restarts_counting_on_restart() {
    ctl->setCompletion(CompletionMode::LoopCount, 2);
    ctl->start();
    finishTrack();  // play 2 of 2
    ctl->restart(); // play 1 of 2 again
    finishTrack();
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
}

static void completion_next_plays_following_track() {
    ctl->setCompletion(CompletionMode::Next);
    ctl->start();
    finishTrack();
    TEST_ASSERT_EQUAL_STRING("b.wav", lastOpened());
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
}

static void completion_next_without_wrap_stops_after_last_track() {
    ctl->setCompletion(CompletionMode::Next);
    ctl->setWrapPlaylist(false);
    ctl->select(2);
    ctl->start();
    finishTrack();
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());
    TEST_ASSERT_EQUAL_STRING("a.wav", pl->current().c_str()); // ready to start over
}

static void completion_next_with_wrap_continues_from_first_track() {
    ctl->setCompletion(CompletionMode::Next);
    ctl->setWrapPlaylist(true);
    ctl->select(2);
    ctl->start();
    finishTrack();
    TEST_ASSERT_EQUAL_STRING("a.wav", lastOpened());
    TEST_ASSERT_EQUAL(PlayState::Playing, ctl->state());
}

static void completion_next_follows_preset_order() {
    pl->setPresetOrder({"c.wav", "a.wav", "b.wav"});
    pl->setOrder(Playlist::Order::Preset);
    ctl->setCompletion(CompletionMode::Next);
    ctl->start();
    finishTrack();
    finishTrack();
    TEST_ASSERT_EQUAL_STRING("c.wav", fb->opened[0].c_str());
    TEST_ASSERT_EQUAL_STRING("a.wav", fb->opened[1].c_str());
    TEST_ASSERT_EQUAL_STRING("b.wav", fb->opened[2].c_str());
}

static void reset_volume_on_completion_option() {
    ctl->setCompletion(CompletionMode::LoopForever);
    ctl->start();
    ctl->adjust(Setting::Volume, Adjust::Set, 70);
    finishTrack();
    TEST_ASSERT_EQUAL_FLOAT(70, fb->volume); // off by default

    ctl->setResetVolumeOnComplete(true);
    finishTrack();
    TEST_ASSERT_EQUAL_FLOAT(25, fb->volume);
    TEST_ASSERT_EQUAL_FLOAT(25, ctl->setting(Setting::Volume).value());
}

static void update_does_nothing_while_paused_or_idle() {
    fb->ended = true;

    ctl->update();
    TEST_ASSERT_EQUAL(PlayState::Idle, ctl->state());

    fb->ended = false;

    ctl->setCompletion(CompletionMode::LoopForever);
    ctl->start();
    ctl->pause();

    fb->ended = true;

    ctl->update();
    TEST_ASSERT_EQUAL(PlayState::Paused, ctl->state());
    TEST_ASSERT_EQUAL(1, fb->opened.size());
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(start_with_empty_playlist_fails);
    RUN_TEST(start_plays_first_track_with_current_volume_and_speed);
    RUN_TEST(start_while_playing_does_not_reopen);
    RUN_TEST(failed_open_stays_idle);
    RUN_TEST(pause_and_resume);
    RUN_TEST(pause_and_resume_only_from_the_right_state);
    RUN_TEST(start_while_paused_resumes_without_reopening);
    RUN_TEST(toggle_pause_flips_between_playing_and_paused);
    RUN_TEST(restart_reopens_current_track);
    RUN_TEST(restart_from_idle_plays_selected_track);
    RUN_TEST(stop_closes_and_keeps_selection);
    RUN_TEST(next_while_playing_plays_next_track);
    RUN_TEST(next_while_idle_only_moves_selection);
    RUN_TEST(next_while_paused_plays_next_track);
    RUN_TEST(manual_next_and_previous_wrap);
    RUN_TEST(select_picks_track_from_playlist);
    RUN_TEST(select_random_uses_random_source);
    RUN_TEST(skip_forward_and_backward_by_skip_amount);
    RUN_TEST(skip_backward_stops_at_start);
    RUN_TEST(skip_forward_past_end_completes_track);
    RUN_TEST(skip_when_idle_fails);
    RUN_TEST(skip_while_paused_stays_paused);
    RUN_TEST(skip_amount_can_be_adjusted);
    RUN_TEST(volume_changes_apply_immediately);
    RUN_TEST(adjust_reports_invalid_changes);
    RUN_TEST(speed_changes_apply_immediately);
    RUN_TEST(completion_stop_returns_to_idle);
    RUN_TEST(completion_loop_forever_replays_until_stopped);
    RUN_TEST(completion_loop_count_plays_the_track_n_times);
    RUN_TEST(loop_count_restarts_counting_on_restart);
    RUN_TEST(completion_next_plays_following_track);
    RUN_TEST(completion_next_without_wrap_stops_after_last_track);
    RUN_TEST(completion_next_with_wrap_continues_from_first_track);
    RUN_TEST(completion_next_follows_preset_order);
    RUN_TEST(reset_volume_on_completion_option);
    RUN_TEST(update_does_nothing_while_paused_or_idle);
    RUN_TEST(start_skips_unplayable_tracks_and_reports_them);
    RUN_TEST(next_and_previous_skip_unplayable_tracks_in_their_direction);
    RUN_TEST(explicitly_selected_unplayable_track_is_not_skipped);
    RUN_TEST(gives_up_when_nothing_is_playable);
    RUN_TEST(completion_next_skips_unplayable_tracks);

    return UNITY_END();
}
