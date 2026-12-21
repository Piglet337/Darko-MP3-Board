# Darko MP3 Board: user guide

Preparing the microSD card, the audio format and outputs, the LED buttons, and every serial console command and error code.

1. Format the 16 GB microSD card as **FAT32**.
2. Copy the `.wav` files to the **root** of the card. Folders, hidden files (including macOS `._` files) and other file types are ignored. See [Audio format](#audio-format-wav-only) for converting other audio.
3. Optional playlists: every `.m3u` file in the root is a playlist, with one file name per line. Lines starting with `#` are ignored, and listed files that aren't on the card are skipped. Playlist 0 (`all`) always holds every track in alphabetical order; the `.m3u` playlists are numbered 1, 2, … in file-name order and play in their listed order. The board starts on `playlist.m3u` if it exists, otherwise on playlist 0. Switch with `playlists` / `playlist <id|name>` on the console.
4. Optional per-track settings: a `tracks.ini` in the root overrides volume, speed and skip amount for individual tracks:
   ```
   # [file name] then <volume|speed|skip>_<min|max|step|default> = value
   [Loud Song.wav]
   volume_default = 40
   volume_max = 80
   volume_step = 2
   [Slow intro.wav]
   speed_default = 0.8
   ```
   `step` can also be written `increment` or `interval`. A track's `default` sets its starting level while it plays; the next track without one goes back to the listener's level. Min/max/step overrides apply only while that track plays. Mistakes are reported on the serial console with their line numbers.
4. Insert the card, connect the speaker and power the board over USB-C.

[![Use cases](../images/diagrams/use_cases.svg)](../images/diagrams/use_cases.svg)

*Original: [use_cases.svg](../images/diagrams/use_cases.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

## Audio format: WAV only
The board plays uncompressed **WAV** files (`.wav` or `.wave`): PCM, 8/16/24/32-bit, any sample rate the amplifier accepts (8–96 kHz), mono, stereo or more channels. Other files are ignored. A WAV it can't play (for example a compressed one) is skipped, and the console says why (`ok: playing b.wav (skipped: cannot play a.wav: compressed WAV (format 0x0055); save it as PCM)`).

To convert other audio, export it as 16-bit PCM WAV (44.1 kHz is a good default) from Audacity or similar, or use `ffmpeg -i song.mp3 -acodec pcm_s16le -ar 44100 song.wav`. A 16 GB card holds about 24 hours of 44.1 kHz 16-bit stereo.

## Audio outputs
The custom PCB has four audio outputs on one I2S bus, all playing at once:
- **2 digital:** two MAX98357A amplifiers drive speakers on `SPK1` (left) and `SPK2` (right), 3.2 W each.
- **2 analog:** a PCM5102A DAC gives left and right at line level on a 3.5 mm jack (`LINE`) and a 3-pin header, for powered speakers or an external amplifier.

Choose **mono** or **stereo** with `output mono` or `output stereo` (default `stereo`). In mono every output plays (L+R)/2. Fit only the outputs a build needs; see [hardware.md](hardware.md#audio-outputs-2-digital-2-analog-mono-or-stereo). On the breadboard prototype, one MAX98357A gives mono and two give stereo. Multichannel WAV files (for example 5.1) are downmixed to the chosen output without clipping.

## LED buttons
The board supports up to 10 LED buttons (4-pin JST ports p1–p10; p10 only on the custom PCB). Each one has a **press** action and a **hold** action, set in [config.h](../../firmware/Darko_MP3_Firmware_Source/config.h). Any action from the table below can be assigned: `play restart pause resume toggle stop next prev random fwd back skip_up skip_down skip_reset vol_up vol_down vol_reset speed_up speed_down speed_reset`.

| Port | Press | Hold |
|---|---|---|
| p1 | restart | stop |
| p2 | play/pause (`toggle`) | stop |
| p3 | next | next |
| p4 | previous | previous |
| p5 | skip forward | skip forward |
| p6 | skip back | skip back |
| p7 | volume up | volume up |
| p8 | volume down | volume down |

**Button events.** Each switch is debounced (30 ms) and reports four things:
- **press:** the switch went down.
- **hold:** it has been down for the hold time (1 s). The **hold action** runs now, once.
- **release:** it came back up, with how long it was held. If that was before the hold time, the **press action** runs now.
- **held time:** how long it has been down, measured from the first contact, so the debounce delay isn't counted.

Every event is printed on the serial console (`[button] p1 press`, `[button] p1 hold`, `[button] p1 release after 1240 ms (held)`), and `buttons` shows each switch's state (`switch pressed 820 ms`, `switch pressed 1300 ms, holding`, `switch released (last press 250 ms)`). The debounce and hold times are `DEBOUNCE_MS` and `LONG_PRESS_MS` in [config.h](../../firmware/Darko_MP3_Firmware_Source/config.h).

All LEDs are on at 50% at boot. The pins for each port are in [hardware.md](hardware.md#led-button-ports).

[![Button state machine: press, hold, release](../images/diagrams/state_button.svg)](../images/diagrams/state_button.svg)

*Original: [state_button.svg](../images/diagrams/state_button.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

[![LED state machine](../images/diagrams/state_led.svg)](../images/diagrams/state_led.svg)

*Original: [state_led.svg](../images/diagrams/state_led.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

## Serial console
Every feature is available from a serial terminal at 115200 baud (`pio device monitor`). Type `help` to list the commands.

| Feature | Commands |
|---|---|
| Playback | `play` (start, or resume when paused) · `restart` · `pause` · `resume` · `toggle` · `stop` |
| Track navigation | `next` · `prev` · `select 3` or `select song name.wav` · `random` · `list` |
| Play order (current playlist) | `order alpha` · `order preset` (the `.m3u` order) · `order shuffle` |
| Skip within track | `fwd` · `back` |
| Skip amount (seconds) | `skip up` · `skip down` · `skip reset` · `skip set 15` · `skip min 1` · `skip max 300` · `skip step 5` · `skip default 10` |
| Volume (%) | `vol up` · `vol down` · `vol reset` · `vol 40` · `vol set 40` · `vol min 0` · `vol max 100` · `vol step 5` · `vol default 25` |
| Speed (×) | `speed up` · `speed down` · `speed reset` · `speed set 1.25` · `speed min/max/step/default <v>` |
| When a track ends | `mode stop` (go idle) · `mode loop` (until stopped) · `mode loop 3` (play 3 times in total) · `mode next` (next in the play order) |
| Options | `wrap on/off` (in `next` mode, go back to the first track after the last) · `volreset on/off` (reset volume to default when a track ends) |
| Speaker output | `output` (show) · `output mono` · `output stereo` |
| Tracks and playlists | `track` or `track 3` (length, alphabetical index, overrides) · `playlists` · `playlist 2` or `playlist party` |
| Info | `status` · `list` (with lengths) · `errors` / `errors clear` · `rescan` (re-read the card) · `version` · `ping` · `help` |
| Buttons | `buttons` (ports, pins, functions, switch state and held time, LED state) |
| LED on/off | `led <buttons> on` · `led <buttons> off` · `led <buttons> status` |
| LED toggles | `led <buttons> toggle` (on/off) · `toggle maxoff` (max/off) · `toggle maxmin` (max/min) |
| LED brightness (%) | `led <buttons> bright up/down/reset` · `bright 40` · `bright set/min/max/step/default <v>` |
| LED patterns | `led <buttons> pattern pulse` (or `blink`, `bounce`, `flicker`, a custom name, or its ID number) |
| Pattern sync | `led <buttons> sync on` (default: all LEDs on a pattern follow one global clock, so an LED that leaves and comes back is back in step) · `sync off` (the pattern restarts from its beginning whenever it's set on that LED) |
| Patterns | `patterns` (list) · `pattern <name\|id>` (show) · `pattern <name\|id> <parameters>` (change, or create a new one if the name is new) |

**Choosing buttons:** `<buttons>` is one or more of these, comma-separated without spaces:
- `all`
- a port: `p3`, `port3`, or a range `p1-4`
- a GPIO (switch or LED pin): `gpio7`, `g15`
- a function label: `play`, `next`, `vol_up` …
- a group: `playback`, `navigation` (= `intertrack` + `intratrack`), `intertrack`, `intratrack`, `adjustment` (= `volume` + `speed`), `volume`, `speed`

For example: `led p1,volume,gpio39 pattern pulse`.

**Pattern parameters** (`pattern <name|id> key value …`). Each cycle runs rise → high → fall → low. High is the LED's max brightness and low is its min.

| Parameter | Meaning |
|---|---|
| `rise <ms>` · `fall <ms>` | fade-in / fade-out time |
| `high <ms>` · `low <ms>` | time at max / min brightness |
| `ramps in` / `ramps out` | whether `high`/`low` include the rise/fall time (`in`) or come on top of it (`out`, default) |
| `shape <s>` · `rise-shape <s>` · `fall-shape <s>` | `linear`, `ease-in` (exponential), `ease-out` (R-curve), `ease-in-out` (S-curve), `bounce` |
| `period <ms>` *or* `freq <hz>` | cycle length. If you also give times, they must add up to it, or the change is cancelled with an error. Given alone, the existing times are scaled to fit. Without one, the period is the sum of the times. |
| `type wave` / `type flicker` | `flicker` shows random levels, each held for a random time between `low` and `high` ms |

Built-in patterns: `1 pulse` (1 s S-curve up and down), `2 blink` (1 Hz), `3 bounce` (ease-out rise, bouncing fall), `4 flicker`. A new name creates a custom pattern, numbered from 5. For example, `pattern heartbeat rise 80 high 40 fall 300 low 580 shape ease-out`.

Button, LED and pattern changes made from the console aren't saved and reset at the next boot.

**Errors:** every problem the board hits is printed on the serial console as `[error] E203 unsupported WAV format: song.wav (audio)`, counted, and kept (the last 16) for the `errors` command. Codes are grouped by area (hundreds digit) and are defined in [error.h](../../firmware/lib/DarkoMP3Board/src/error.h) / [error.cpp](../../firmware/lib/DarkoMP3Board/src/error.cpp):

| Code | Area | Severity | Meaning |
|---|---|---|---|
| E101 | SD card | error | no microSD card, or it can't be read |
| E102 | SD card | error | microSD card is read-only |
| E103 | SD card | warning | cannot open file |
| E201 | Audio | warning | not a WAV file |
| E202 | Audio | warning | compressed WAV; save it as PCM |
| E203 | Audio | warning | unsupported WAV format |
| E204 | Audio | warning | damaged WAV header |
| E205 | Audio | error | I2S audio driver failed to start |
| E301 | Settings | warning | expected [track name] or setting = value |
| E302 | Settings | warning | setting before any [track name] |
| E303 | Settings | warning | unknown setting |
| E304 | Settings | warning | setting needs a number |
| E401 | Leds | warning | no LED PWM channel left |
| E501 | Update | error | firmware image is empty |
| E502 | Update | error | cannot start firmware update |
| E503 | Update | error | firmware image was not completely written |
| E504 | Update | error | firmware image is invalid |

[![Player state machine](../images/diagrams/state_player.svg)](../images/diagrams/state_player.svg)

*Original: [state_player.svg](../images/diagrams/state_player.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

[![End-of-track (completion) sub-state machine](../images/diagrams/state_completion.svg)](../images/diagrams/state_completion.svg)

*Original: [state_completion.svg](../images/diagrams/state_completion.svg), drawn by [make_design_diagrams.py](../../software/tools/make_design_diagrams.py)*

**How navigation behaves:** `next`, `prev`, `select` and `random` start the new track if something is playing or paused. When the player is stopped, they only move the selection; `play` then starts it.

**Defaults** (set in [config.h](../../firmware/Darko_MP3_Firmware_Source/config.h)): volume 25% (0–100, step 5), speed 1.0× (0.5–2.0, step 0.1), skip 10 s (1–300, step 5), end-of-track mode `stop`, wrap on. Changes made from the console are not saved and reset at the next boot.

**Known limitations:**
- Speed changes the playback rate, so the pitch rises and falls with it (no time-stretching).
