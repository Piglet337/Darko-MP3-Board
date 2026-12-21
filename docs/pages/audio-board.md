# Darko MP3 Audio Board (226MP3): specification and plan

**Status: proposal (2026-12-21). Nothing is built.** This page defines the Darko MP3 Audio Board, product number **226MP3**, the redesign that follows the [MP3 Button board](../MASTER.md). Once approved it replaces the [Peripheral variant](peripheral.md): one board does both jobs, chosen with a MODE button. Review it before anything changes in Altium, the firmware or the enclosure scripts. Values marked *est* are estimates to check against datasheets and on the bench; parts marked *candidate* are not chosen yet.

## 1. Purpose

A headless audio board for retail fixtures with speakers and headphones. It runs either:
- **Standalone:** it plays from its own microSD card by the rules in its card config, with no host; or
- **Peripheral:** a BrightSign (or any host) sends it commands over USB serial.

Retail triggers (pick-up, motion, contact closures) are handled elsewhere. The board only receives commands such as start, stop, volume and so on.

## 2. Requirements

| Area | Requirement | Decision |
|---|---|---|
| Power | Supply input | **12 V DC only.** USB-C does not power the board. The 12 V supply is sized to the cartridges fitted (§3) |
| Data in | USB-C data line | USB CDC serial: commands, console, firmware update. **The BrightSign accepts it** (confirmed 2026-12-21) |
| Data in | 3.5 mm AUX | **Analog audio input only.** Serial goes over USB |
| Buttons | BOOT, RESET, MODE | MODE switches Standalone ↔ Peripheral and is saved in flash |
| Control | ESP32-S3-WROOM-1 | **ESP32-S3-WROOM-1-N16R8** (PSRAM for several streams and the delay lines) |
| Control | Input → action logic | Command set + card-configured action map (§6) |
| Outputs | **Digital and analog on any port** | 6 port slots, each taking an **output cartridge** (§3). Rev A: 3.5 mm analog, amplifier, split mono, USB-C digital, expander, Bluetooth, Auracast |
| Outputs | Speakers | Vary by client. Powered speakers (e.g. JLab JBuds Party in retail/demo mode) on the 3.5 mm or split-mono cartridge; USB-C speakers on the USB-C cartridge; Bluetooth-only speakers (e.g. JLab Go Party) on the Bluetooth cartridge, one each; Auracast speakers and headphones, any number, on the Auracast cartridge; no speaker-brand groupings; passive speakers on the amplifier cartridge. Powered speakers get their power from their own supply or USB cable, **never from this board** |
| Outputs | Headphones | 3.5 mm, USB-C, Bluetooth or Auracast cartridge |
| Outputs | Expandable to N | Expander cartridge links a second board, both in sync: up to 10 outputs (§3) |
| Playback | Discrete, simultaneous, sync, async; per-output delay | §5 |
| Playback | Mono, stereo, surround | Multichannel WAV split to outputs, or synced stems (§5) |
| LEDs | PWR/brownout, BSY/STATUS, MODE | MODE LED **on = Standalone, off = Peripheral** |
| Constraints | Error handling, onboard logging | §7 |
| Constraints | Firmware update | USB, USB serial, microSD, wireless AP (§8). Images are **not signed** for now |
| Documents | Part numbers | `226MP3-S-Rev#` and `226MP3-C#-Rev#` (§9); the firmware reads the PCBA and cartridge part numbers |

## 3. Hardware

### Ports and output cartridges

Every port must give digital or analog audio, and clients mix them. A 3.5 mm jack, a speaker-amplifier output and a USB-C port can't share one connector safely. So:

- The **main board (PCBA, C3)** sends **digital audio (TDM) to every port**. It has no DACs or amplifiers on the outputs itself.
- Each port is a **slot** that takes an **output cartridge (daughter board, C4 and up)**. The cartridge turns the port's two channels (L and R) into whatever that port needs, and carries the port's output connector.
- Any cartridge fits any slot, so a client's mix of outputs is a choice of cartridges, not a new PCB.

**Rev A cartridges:**

| C# | Cartridge | What it does | Parts *(candidates)* | Output connector |
|---|---|---|---|---|
| C4 | **3.5 mm analog** | Stereo line level for powered speakers (AUX) and headphones (16–32 Ω) | Stereo DAC with TDM slot select (e.g. TI PCM5122 family) + ground-referenced headphone / line driver (e.g. TI TPA6138A2) | 1 × 3.5 mm stereo jack |
| C5 | **Amplifier** | Drives a pair of passive speakers from 12 V: about 7 W / ch into 8 Ω, 14 W into 4 Ω *(est)* | Stereo class-D amplifier with TDM input and I2C control (e.g. TI TAS5805M) | 4-pin speaker terminal (L+ L− R+ R−) |
| C6 | **Split mono** | The port's L and R as **two separate mono outputs**, e.g. two single speakers from one port. Each jack carries its channel on both tip and ring, so a stereo plug hears it in both sides | Same DAC and driver as C4 | 2 × 3.5 mm jacks, marked L and R |
| C7 | **USB-C digital** | Plays to USB-C speakers and headphones of **both kinds**: ones with their own DAC (USB Audio Class, digital) and passive ones (USB-C analog audio adapter mode). It detects which kind is plugged in | Its own small USB-host MCU (e.g. an ESP32-S3 chip running ESP-IDF's USB audio host) for digital devices; a USB-C audio switch (e.g. onsemi FSA4480) + the C4 DAC and driver for passive ones; 5 V / 0.5 A current-limited VBUS for the device | 1 × USB-C receptacle |
| C8 | **Expander** | Links this board to a second Audio Board so both play **sample-locked**: one clock, one set of commands (below) | RS-485 / LVDS line drivers for the clock and two serial links | 1 × RJ45 for a standard Cat 6 cable |
| C9 | **Bluetooth** | Streams the port's stereo audio over Bluetooth to **one** Bluetooth speaker or headphone, e.g. the JLab Go Party (no AUX; USB-C for charging only) | Its own pre-certified Bluetooth module with Classic Bluetooth audio (A2DP source), e.g. **Espressif ESP32-MINI-1** (original ESP32; the ESP32-S3 has no Classic Bluetooth) | Antenna in the front of the shell, outside the enclosure wall; a pairing LED on the front face |
| C10 | **Auracast broadcast** | Broadcasts the port's stereo audio over Bluetooth LE Audio (Auracast) to **any number** of LE Audio / Auracast speakers and headphones | Its own pre-certified LE Audio module, e.g. a **Nordic nRF5340** module (the ESP32-S3 has no LE Audio) | Antenna in the front of the shell, outside the enclosure wall; a broadcast LED on the front face |

**One link or many:** C9 reaches one speaker per cartridge but works with today's ordinary Bluetooth speakers (e.g. the JLab Go Party). C10 reaches any number of devices from one cartridge, but only ones that support Auracast. A fixture can mix both.

**No speaker-brand groupings** (decided 2026-12-21): the board never relies on a speaker's own linking feature (e.g. JLab party mode, where one speaker passes audio on to others of the same brand). Every Bluetooth speaker is reached directly by its own C9 cartridge or by a C10 broadcast. Speakers in a fixture are set up with their own linking modes off.

**C9, the Bluetooth cartridge** (added to rev A 2026-12-21):
- **One speaker per cartridge.** A Bluetooth audio link goes to one device; for two Bluetooth speakers, fit two C9 cartridges.
- **Pairing by command**, from the BrightSign or a PC: `bt <port> scan` lists nearby speakers, `bt <port> pair <name|address>` pairs one, `bt <port> forget` clears it. The pairing is saved on the cartridge, so it **reconnects by itself** after power-up or a dropout, and moves with the cartridge to another slot. In Standalone mode, `/actions.ini` can name the speaker to pair with.
- **Locked to its speaker.** The cartridge only connects to its paired speaker and accepts no incoming connections. Once the cartridge is connected, most speakers refuse a second source, so a customer's phone can't take it over; check on the Go Party, and set the speaker up in the fixture so it isn't left in pairing mode.
- **Delay:** Bluetooth adds about 150–250 ms *(est)*, different for each speaker model. The per-output delay (§5) holds the wired outputs back to match. Bluetooth audio is not sample-locked: expect it to stay within about ±10–20 ms *(est)* of the wired outputs after the delay is set. Fine for background music; not for a surround group.
- **Volume:** set on the board as for every output; if the speaker supports remote volume (AVRCP), the board keeps the speaker at a fixed level so the board's limits apply.
- **Audio:** the standard Bluetooth codec (SBC) at 48 kHz, so no resampling. Quality is good for retail background audio, below the wired outputs.
- **Events:** `[bt] 4 connected "JLab Go Party"`, `[bt] 4 lost` (it keeps trying to reconnect), logged like other port events.
- **Radio:** the cartridge's own module is pre-certified, so it doesn't need its own radio certification. Several C9 cartridges side by side and the main board's Wi-Fi update AP share the 2.4 GHz band: to test with all 6 slots fitted. The antenna sits outside the wall so the enclosure doesn't block it.

**C10, the Auracast broadcast cartridge** (added to rev A 2026-12-21):
- **One broadcast, any number of listeners.** The cartridge sends its port's stereo audio as an Auracast broadcast, like a radio station. Every LE Audio / Auracast speaker or headphone in range can join it; there's no per-device pairing and no limit on how many listen.
- **Several streams:** one C10 per stream. E.g. two headphone stations with different audio = two C10 cartridges, each its own broadcast, set on two different ports.
- **Broadcast name and code:** `bcast <port> name "<name>"` sets the name listeners see; `bcast <port> code <code>` sets a broadcast code (encryption), so only devices set up with the code can join. In a shop, **use a code**: without one, any customer's Auracast earbuds can listen in. Both are saved on the cartridge.
- **Joining:** speakers and headphones join through their own app or button (Auracast "scan and join"), or through an Auracast assistant (a phone app or a transmitter remote). Fixtures set their devices up once; they rejoin by themselves after power-up.
- **Delay:** about 20–40 ms *(est)*, the same for every listener of one broadcast (LE Audio plays all receivers on a shared timing), so all its listeners stay together. The per-output delay lines the wired outputs up with it.
- **Audio:** LC3 codec at 48 kHz. Quality is better than C9's SBC at a similar bit rate.
- **Receivers are the catch:** most Bluetooth speakers sold today are not Auracast receivers, and the JLab Go Party most likely isn't (to check). C10 is for clients who choose Auracast speakers or headphones.
- **Events:** `[bcast] 5 on "Darko Station 1"`, `[bcast] 5 off`, logged like other port events. A broadcast doesn't report who is listening.
- **Radio:** pre-certified module; shares 2.4 GHz with C9 cartridges and the Wi-Fi update AP, so it's part of the all-slots radio test.

**Later variants:** S/PDIF / optical (C# to assign), 3.5 mm analog + amplifier on one cartridge (C# to assign), blank cover for an empty slot (C# to assign).

**C7, the USB-C cartridge, is the most complex.** It has its own MCU and firmware, and USB audio devices differ (supported sample rates, their own volume control, their own delay). Build it first as a prototype on a dev board with a few target devices before its PCB. Its firmware is updated by the main board through the slot's serial lines, so it never needs a separate cable. A USB audio device adds its own delay; the per-output delay (§5) lines it up with the rest.

**C8, the expander, links two boards like this** (decided 2026-12-21: **2 boards**, cable **at least 3 m**):
- The board the host talks to is the **leader**; the second board is the **follower**. One Cat 6 cable joins the two expander cartridges. Which end is the leader is set by command (`chain role leader|follower`) and saved in flash, so both ends use the same cartridge.
- The leader sends its audio clock over the cable. The follower runs its TDM buses from that clock instead of its own, so both boards' ports stay sample-locked.
- The leader passes on commands for the follower's ports and collects its replies, events and logs. The host sees one board with **10 output ports**: 1–5 on the leader, 6–10 on the follower (each board has the expander in its slot 6). Every port keeps its own delay setting.
- Each board plays from its own microSD card, so both cards hold the same files.
- The follower needs its own 12 V supply.
- Cable: designed and tested for **5 m** (the 3 m minimum plus margin), standard Cat 6 patch cable. A longer run or a third board is not in rev A; the differential drivers leave room to extend later.

Every cartridge has:
- an **ID EEPROM** (e.g. 24C02) holding its part number `226MP3-C#-Rev#` and serial number, so the firmware knows what is in each slot (§9);
- a mute / enable line from the main board, for click-free switching;
- its own I2C bus segment through a mux on the main board, so every cartridge of a kind is identical (no address straps).

### Cartridges: plug in like a flash drive

No cartridge is a bare PCB, and none plugs into a fragile header. Each one has a closed plastic shell with the cartridge PCB inside, and slides into a port slot from **outside** the enclosure, the way a USB flash drive goes into a port or an SFP module into a network switch.

| Feature | How |
|---|---|
| Closed shell | Two-part shell (PLA prototype, moulded later) around the cartridge PCB. Only the gold card-edge fingers at the back and the output connector at the front are exposed. The label carries the cartridge's `226MP3-C#-Rev#` and its variant name |
| Card-edge plug | The cartridge PCB's own edge is the plug: hard-gold fingers, like an M.2 or SD card. No connector part on the cartridge, so nothing on it to snap off |
| Slot | A card-edge socket on the main board, behind a **guide channel** in the enclosure. The channel takes the cartridge's weight and any sideways load, not the socket |
| Cable pull | The output connector is part of the cartridge's front face. A tug on a cable pulls against the shell and the enclosure wall, not the solder joints |
| Retention | A **snap latch** on the cartridge that clicks into the enclosure wall; press the tab to pull it out. Optional M2 thumb screw for fixtures that get moved around |
| Keying | A notch in the card edge and a matching key in the socket: a cartridge only goes in one way up, and only into a Darko slot. The slot is not a USB, HDMI or SFP shape, so no consumer plug fits it by mistake |
| Hot-plug | Staggered fingers: ground mates first, power second, signals third, and the **slot-present** finger last. Each slot's power goes through a current-limiting load switch. The firmware sees the cartridge arrive, reads its ID, sets it up and unmutes; on removal it mutes first. No power-off needed to swap a cartridge |
| Empty slot | A blank cover closes an unused slot |
| Size *(est)* | About 22 W × 12 H × 55 L mm. The amplifier's terminal, the split-mono pair of jacks and the expander's RJ45 (about 16 mm wide) need a wider front face: their shell widens only outside the wall, so **every cartridge uses the same slot** |

**Slot connector** (per port, about 26 fingers on a 1.0 mm pitch *est*):

| Group | Lines |
|---|---|
| Audio | TDM BCLK, WS, DATA out (to the cartridge); DATA in (from the cartridge, for a future input cartridge) |
| Board sync | SYNC_CLK, SYNC_FS: the board clock, out to an expander on the leader, in from an expander on a follower |
| Control | I2C SDA/SCL (muxed per slot); mute/enable; slot-present; reset |
| Smart cartridges | UART TX/RX, BOOT: talk to and update a cartridge's own MCU (C7, C8, C9, C10) |
| Power | 12 V (2 fingers), 5 V, 3.3 V, GND (4 fingers) |

**Slot arrangement (decided 2026-12-21): 6 slots in one row** along the output wall, numbered 1–6 from left to right as seen from outside. At about 24 mm per slot the output wall is about **150 mm** wide *(est)*, so the enclosure grows from today's 106 mm to roughly 160 mm on that side. The main board's output edge is as long as the row of sockets; the input edge (12 V, USB-C, AUX in, microSD) is opposite.

### Main board

```
12 V ─┬─ buck → 5 V ─┬─ LDO → 3.3 V (ESP32-S3, ADC, SD, mux, EEPROMs)
      │              └─ filtered 5 V → slots
      └─ 12 V → slots (amplifier cartridges)

            I2S0 TDM8 out ─────► SLOT 1-4 (2 TDM channels each)
ESP32-S3 ─┤
            I2S1 TDM out ──────► SLOT 5-6 (+ spare channels)
            I2S1 in ◄─────────── ADC ◄── AUX IN jack
            clock: own, or SYNC from an expander (follower)
            I2C ── mux (8 ch) ─► one segment per slot; main-board EEPROM
            UART ── mux ───────► smart cartridges (C7, C8, C9, C10)
            SDMMC 4-bit ───────► microSD
            USB ───────────────► USB-C (data only)
```

| Block | Part | Why |
|---|---|---|
| MCU | ESP32-S3-WROOM-1-N16R8 | 2 I2S ports with TDM (master or slave clock), native USB, Wi-Fi for the update AP. PSRAM uses GPIO 35–37 |
| AUX in | Stereo audio ADC with I2S out, e.g. TI PCM1808 *(candidate)* | AUX audio goes into the ESP, so it can go to any port and be mixed |
| I2C mux | 8-channel, e.g. TI TCA9548A *(candidate)* | One segment per slot (6), one for the main board |
| UART mux | Analog switch or the ESP's GPIO matrix | Talks to one smart cartridge at a time |
| Clock select | ESP I2S in master mode (leader / single board) or slave mode from SYNC (follower) | Sample-locked chains |
| ID EEPROM | 24C02 class | The PCBA's part number `226MP3-C3-Rev#` and serial number, written at production test |
| Storage | microSD, SDMMC 4-bit | Several WAV streams plus logging at once (today: SPI) |
| Power | 12 V DC jack, reverse-polarity and TVS protection, buck 12→5 V, LDO 5→3.3 V | |
| PWR LED | Driven by a voltage supervisor on 3.3 V, not by the ESP | Shows brownout even when the ESP is held in reset |
| STATUS LED | ESP GPIO | Busy / error patterns, as today |
| MODE LED | ESP GPIO | On = Standalone, off = Peripheral |
| Buttons | BOOT (GPIO0), RESET (EN), MODE (non-strapping GPIO) | |
| Debug | UART0 test pads (GPIO43/44, GND) | Bench console without USB |

**Board:** 4 layers recommended. New Altium project and layout file: `hardware/pcb_audio/design/`, `software/tools/board_layout_audio.py`, `--board audio` in the scripts. Each cartridge is its own small Altium project.

### Power

The board keeps one 12 V input in every build. The **12 V supply is chosen per build from the cartridges fitted**, not by changing the board:

| Build *(est)* | Supply |
|---|---|
| Main board + analog / split-mono / expander cartridges | 12 V / 1 A |
| Each USB-C cartridge | add about 0.4 A (its MCU + up to 0.5 A at 5 V for the device) |
| Each Bluetooth or Auracast cartridge | add about 0.05 A *(est)* |
| Each amplifier cartridge | add about 1.5 A at full power (about 0.5 A at normal music levels) |
| 6 amplifier cartridges, full power | 12 V / 10 A |

The 12 V input connector and the main board's 12 V traces are rated for the largest build (10 A *est*), so a bigger supply never needs a board change. The speakers' own power (external supply or USB cable) is outside this board.

**Grounding:** the BrightSign's ground, the 12 V supply's ground and each powered speaker's ground (if on its charger) can all join through the cables, and so do the boards of an expander chain. The expander's line drivers are differential to tolerate this. Keep the analog ground clean, and test for hum with a real BrightSign, a speaker on its charger and a two-board chain before rev A.

## 4. Host: BrightSign

Candidate models: LS424, LS425, LS445; XD1034, XD1035, XD1036; XT1144, XT1145, XT1146.

| Item | Value |
|---|---|
| Link | From the BrightSign's **USB-A** port with a USB-A-to-C cable, or from its **USB-C** port with a USB-C-to-C cable, to the board's USB-C. Messages go both ways on the one link: commands from the BrightSign, replies and events back to it |
| Roles | The BrightSign is the USB host; the board is always the USB device. The board's USB-C has 5.1 kΩ Rd on CC1 and CC2, so a USB-C host port sees a device attached and switches on VBUS and data, as a USB-A port does anyway |
| VBUS | Only sensed (to know a host is connected), never joined to the board's own 5 V: the board takes no power from the BrightSign and never feeds power back into its port |
| Class | USB CDC-ACM serial (the ESP32-S3's native USB). **Accepted by the BrightSign** (confirmed 2026-12-21), so no USB-serial chip is needed |
| BrightSign 3.5 mm serial (TTL) | Not used: USB carries the link. The board's UART0 test pads (3.3 V TTL) can take it on the bench with an adapter cable if ever needed |
| Protocol | ASCII lines, `ok: …` / `error: …` replies, `[…]` events, as in the [Peripheral page](peripheral.md#5-host-link-usb-serial-from-the-brightsign) |

Still to check on the bench with the `darko_peripheral` firmware, **on both the BrightSign's USB-A and its USB-C port**:
- the USB-C port works as a host (data) port on the chosen models, not only for power, and finds the board through a C-to-C cable;
- opening the port doesn't reset the ESP32-S3 or leave it in download mode;
- no hum when the board's audio and the BrightSign share a ground.

## 5. Playback model

The firmware separates **streams** (what is playing) from **outputs** (where it is heard).

- A **stream** reads one WAV file (or the AUX input) and has its own position, playlist and transport (play, pause, stop, next).
- An **output** is a port (`3`) or one channel of a port (`3L`, `3R`). On a split-mono cartridge, `3L` and `3R` are its two jacks. Each output has its own mute, volume, min / max / default volume and delay.
- **Routing** connects an output to a channel of a stream. All ports share one clock (across an expander chain too), so outputs on the same stream stay sample-locked.

| Term | How it works |
|---|---|
| **Discrete** | Change one output: `out 3 on`, `out 3L mute` |
| **Simultaneous** | Change several or all at once: `out 1-4 on`, `out all vol 60` |
| **Synchronous** | Several outputs on one stream. An output that joins starts at the stream's current position; one that leaves doesn't disturb the others |
| **Asynchronous** | Separate streams, e.g. port 1 (headphone) on stream A and port 2 (headphone) on stream B, each with its own file and timing. Also several outputs on different channels of one track |

**Limits *(est)*:** 3 streams at once per board (e.g. 2 headphone stations + 1 speaker group). Every file must have the **same sample rate** (48 kHz recommended) so all ports can share one clock. A conversion script in `software/tools/` fixes files that don't match.

**Surround: yes, both ways work.**
1. **One multichannel WAV** (e.g. 5.1 = 6 channels interleaved, WAVE_FORMAT_EXTENSIBLE). The firmware sends channel *k* to the output mapped to it, e.g. front L/R → port 1, centre → `2L`, LFE → `2R`, rear L/R → port 3. At 48 kHz / 16-bit, 5.1 is 576 KB/s from the card, well inside SDMMC 4-bit.
2. **Stems:** separate mono or stereo WAVs (front, centre, rear …) started on the same sample and played as one synchronous group. Easier to make in normal audio tools.

The format stays WAV only (PCM, 16- or 24-bit).

### Delay

Every output has a **delay setting**, so outputs that should sound together do, even when the speakers behind them don't respond equally fast:

| Item | Value |
|---|---|
| Command | `out <n|nL|nR|all> delay <ms>`, e.g. `out 3 delay 12.5`; saved in flash with the other per-output settings |
| Range and step | 0–500 ms, set to the nearest sample (0.02 ms at 48 kHz) |
| Where | In the firmware, a per-output delay line in PSRAM after routing, so it works on every cartridge. 500 ms of stereo at 48 kHz / 16-bit is 96 KB per port, 576 KB for all 6 *(est)* |
| Uses | Powered speakers and USB-C devices (their own DSP and delay) mixed with amplifier-cartridge speakers in one group; speakers at different distances from the listener (about 2.9 ms per metre); lining a speaker up with a BrightSign's video |
| Helper | `out <n> click`: a short click on that output once a second, to set delays by ear or with a phone's sound meter app |
| Effect on joining | An output joining a synchronous stream joins at the stream's current position minus its own delay, so it stays lined up |

## 6. Control logic

| Piece | What it does |
|---|---|
| Commands | Today's console commands (playback, navigation, volume, playlists, `status`, `errors`, `version`, `ping`) + new `stream …`, `out …`, `mode …`, `ports` (lists each slot's cartridge and part number, across the chain), `chain` (lists the linked boards), `bt` (Bluetooth pairing, C9) and `bcast` (Auracast name and code, C10) |
| Per-output settings | `out <n|nL|nR|all> vol / mute / min / max / default / delay`, saved in flash, so the board enforces the limits whatever the host sends |
| Action map | `/actions.ini` on the card: *input → action(s)*. Inputs: a host command word, MODE button, boot, track end. Lets a fixture define `start` = route ports 1–4 to stream 1, play `welcome.wav`, without firmware changes |
| Modes | **Standalone** (MODE LED on): runs the `boot` action from `/actions.ini` (e.g. loop a playlist). **Peripheral** (MODE LED off): waits for host commands. The MODE button toggles; `mode` sets it too. In a chain, the leader's mode applies |
| Events | `[track] end s1 …`, `[out] …`, `[port] …`, `[chain] …`, `[bt] …`, `[bcast] …`, `[error] …`, `[sd] …`, `[update] …` |

## 7. Errors and logging

- Keep the existing error codes and RAM error log (`errors`).
- Add a **log file on the card**, `/logs/darko.log`, rotated at a set size (e.g. 1 MB × 5 files). It records boot, mode, the cartridges found, commands received, errors and updates, with uptime stamps. A follower's important events also go to the leader's log.
- If there's no card: log to a small LittleFS partition in flash and copy it to the card when one is inserted.
- At boot and on every insertion the firmware reads the slot's ID EEPROM. A cartridge that doesn't answer, has an unknown part number, or a revision the firmware doesn't support: error logged, that port disabled, STATUS shows an error pattern, the other ports keep working.
- Amplifier faults read over I2C (over-temperature, over-current, DC on the output): that port is muted, a `[port] fault` event is sent. USB-C cartridge: device unplugged, unsupported device or VBUS over-current are reported the same way.
- Expander: a follower that stops answering or loses the clock is reported (`[chain] lost 2`); its ports mute and the leader's keep playing.
- Brownout: the ESP's brownout reset + the supervisor-driven PWR LED; the reset cause is logged at the next boot.

## 8. Firmware update

Every path writes the spare OTA slot through the same code as today's SD update (E501–E504 errors), checks the image, and uses ESP-IDF rollback: a new image that doesn't confirm a good boot is rolled back. Images are not signed for now.

| Path | How | Status |
|---|---|---|
| USB | esptool over the native USB (no BOOT press needed; the 12 V supply must be on) | Works today |
| USB serial | `update serial <size> <crc>`, then the image in blocks, with each block acknowledged | New |
| microSD | `firmware.bin` on the card | Done |
| Wireless AP | `update ap`: WPA2 AP, upload page at 192.168.4.1, off again after the update or after 10 min | New (design in [peripheral.md §6](peripheral.md#firmware-update-over-the-access-point)) |

**Cartridges and followers:** the main board's firmware file also carries the firmware for the smart cartridges (C7, C8, C9, C10). After an update, the main board updates any cartridge with an older version through the slot's serial lines. A leader updates its followers over the expander link the same way.

## 9. Part numbers

Product number **226MP3**; every part of the product shares it.

| Item | Format | Rev A |
|---|---|---|
| Full sub-assembly | `226MP3-S-Rev#` | `226MP3-S-Rev1` |
| Enclosure base | `226MP3-C1-Rev#` | `226MP3-C1-Rev1` |
| Enclosure lid | `226MP3-C2-Rev#` | `226MP3-C2-Rev1` |
| PCBA (main board) | `226MP3-C3-Rev#` | `226MP3-C3-Rev1` |
| 3.5 mm analog cartridge | `226MP3-C4-Rev#` | `226MP3-C4-Rev1` |
| Amplifier cartridge | `226MP3-C5-Rev#` | `226MP3-C5-Rev1` |
| Split mono cartridge | `226MP3-C6-Rev#` | `226MP3-C6-Rev1` |
| USB-C digital cartridge | `226MP3-C7-Rev#` | `226MP3-C7-Rev1` |
| Expander cartridge | `226MP3-C8-Rev#` | `226MP3-C8-Rev1` |
| Bluetooth cartridge | `226MP3-C9-Rev#` | `226MP3-C9-Rev1` |
| Auracast broadcast cartridge | `226MP3-C10-Rev#` | `226MP3-C10-Rev1` |

`Rev#` is `Rev1`, `Rev2` … `Rev999`. Later variants (S/PDIF, analog + amplifier, blank cover) take C11 and up when they are made.

**Where the numbers go:**
- Each PCB's silkscreen carries its own `226MP3-C#-Rev#`; the base and lid carry theirs in the print; each cartridge shell's label carries its own; the label on the assembled unit carries `226MP3-S-Rev#`.
- The PCBA and every cartridge store their part number and serial number in their ID EEPROM, written at production test with a console command (`id write …`).
- `version` reports the firmware and the PCBA, e.g. `ok: version 0.2.0 pcba 226MP3-C3-Rev1 sn 000123`; `ports` reports each slot's cartridge. The firmware uses the revisions to adapt to the hardware it finds.
- The generated documents (BOMs, specifications, overlay) take the numbers from one place in the scripts, as today's `PART_NUMBER` does.

## 10. What carries over from the Button board and the Peripheral work

| Kept | Changes |
|---|---|
| Firmware library: player, library / playlists, commands, error log, SD update | Audio output: I2S0 + I2S1 in TDM to 6 port slots, streams, routing and delay instead of one player on one I2S port |
| `darko_peripheral` work: no-button build, `ok`/`error` replies, `version`, `ping`, non-blocking USB writes | Buttons: 10 LED buttons → BOOT / RESET / MODE |
| Console protocol and tests | Outputs: 2 × MAX98357A + PCM5102A on the board → output cartridges per port |
| Docs and script layout (layout file → enclosure, BOMs, mock-ups) | Power: USB-C 5 V → 12 V input; new board, cartridges, enclosure, BOMs and part numbers |

## 11. Open questions

| # | Question | Blocks |
|---|---|---|
| 1 | C7 test device: the JLab Go Party has no USB-C audio (charge-in only), so it is now the **C9 Bluetooth** test speaker. Which USB-C speaker or headphone should C7 be tested with? **Deferred: no test devices yet.** | C7 design |
| 2 | C10 test receivers: which Auracast speakers or headphones should C10 be tested with (and are they what clients would buy)? **Deferred: no test devices yet.** | C10 design |

## 12. Work plan

| Step | Work | Who | Depends on |
|---|---|---|---|
| 1 | Answer the open questions | Darko | — |
| 2 | Bench: USB-A and USB-C links, port-open reset check and hum test on the BrightSign with a Button board running `darko_peripheral` (§4) | Darko | — |
| 3 | Choose and confirm the main board's and each cartridge's parts against their datasheets (TDM slot select, I2C, output level into 10 kΩ and 32 Ω, amplifier power at 12 V, USB-C audio switch); slot connector pinout; power budget | Claude (prep), Darko (approve) | — |
| 4 | Prototypes on dev boards: C7 USB-C audio host with the devices from question 1; C8 clock and command link between two ESP32-S3 boards over 5 m of Cat 6; C9 Bluetooth to a JLab Go Party on an ESP32 dev board (pairing, reconnect, delay, takeover by a phone); C10 Auracast broadcast on an nRF5340 Audio DK to the receivers from question 2 | Claude (firmware), Darko (bench) | 1 |
| 5 | Main-board firmware: streams, routing, delay, `out` / `stream` / `mode` / `ports` / `chain` / `id` commands, ID EEPROMs, hot-plug, multichannel WAV, action map, card logging. Built and unit-tested on the host first | Claude | — |
| 6 | Schematics: main board and the seven rev A cartridges, in new Altium projects | Darko (GUI), Claude (prep, checks) | 3, 4 |
| 7 | Layouts, `board_layout_audio.py`, `--board audio` in the scripts; cartridge shells and slot guides | Darko, Claude | 6 |
| 8 | Enclosure base and lid, overlay, BOMs, specifications, mock-up, part numbers | Claude | 7 |
| 9 | Update over USB serial and over the AP; cartridge and follower updates | Claude | 5 |
| 10 | Order rev A (main board + cartridges) from Altium | Darko | 7, 8 |
