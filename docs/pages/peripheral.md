# Darko MP3_Board_Peripheral: specification and plan

**Status: proposal. The first firmware step is built (`darko_peripheral`, §6); the hardware is not started.** This page defines the Peripheral variant of the Darko MP3 Board and lists the work to make it. Review it before anything changes in Altium, the firmware or the enclosure scripts.

The Peripheral is the [MP3 Button board](../MASTER.md) with its buttons taken out. A BrightSign player controls it over USB serial, and it plays `.wav` files from its own microSD card through the same speaker and line outputs. Its only wireless use is a Wi-Fi access point for firmware updates. The board is made as small as the remaining parts allow.

## 1. What changes

| Area | Button board | Peripheral |
|---|---|---|
| Control | 10 LED buttons (J7–J16) + serial console | Serial commands from the BrightSign only; no buttons, no button LEDs |
| Host link | USB-C (J1): console, firmware upload | USB-C (J1): **the BrightSign's command link** (USB CDC serial, board = device), plus console and upload |
| Wireless | Wi-Fi + BLE available (AP and internet updates planned) | **Wi-Fi only as a temporary access point for firmware updates.** No station mode, no internet, no BLE. Radio off the rest of the time |
| Firmware update | From the microSD card | From the microSD card, or from the update access point |
| Audio | 2 × MAX98357A speakers, PCM5102A line out (J5 jack, J6 header), microSD | Same |
| Status | PWR (D1), STATUS (D2), BOOT / RESET | Same |
| PCB | 100 × 75 mm, layout locked to `board_layout.py` | **New, smallest possible outline**; own Altium project and own layout file |
| Connector edges | Left: USB-C, microSD. Back: all audio outputs | **Left: inputs** (USB-C, microSD). **Right: outputs** (SPK L, SPK R, 3.5 mm jack, L G R header) |
| Enclosure | 106 × 81 × 24 mm, lid with 10-port connector block | **New, smaller box**, plain lid: no connector block |

## 2. Removed from the board

| Designators | Qty | Part | Why it can go |
|---|---|---|---|
| J7–J16 | 10 | JST B4B-XH-A button ports p1–p10 | No buttons |
| Q1–Q10 | 10 | AO3400A LED low-side MOSFETs | No button LEDs |
| R11–R20 | 10 | 100 Ω gate series resistors | With Q1–Q10 |
| R21–R30 | 10 | 100 kΩ gate pull-downs | With Q1–Q10 |

40 parts leave the board, and so do the 20 button and LED nets on GPIO 7, 16, 18, 9, 21 and the rest of the port table in [config.h](../../firmware/Darko_MP3_Firmware_Source/config.h). Those 20 GPIOs are left unconnected (no pads). The firmware leaves them in their reset state.

The off-board items for buttons go too: the XHP-4 housings, crimps and LED buttons in the [enclosure BOM](../../hardware/enclosure/%5BBOM%5D%20Enclosure%20-%20Darko%20MP3%20Board.csv).

**Kept:** U1–U6, J1–J6, SW2, SW3, D1, D2, R1–R10, R31–R35, C1–C20, FB1, mounting holes.

**Could also go (decide before layout):**
- **J6**, the 3-pin line-out header. It carries the same signals as the J5 jack. Removing it saves about 10 mm of edge.
- **SW2 BOOT.** Only needed to force USB download mode after a failed upload. Without it, that recovery needs a test pad and a wire. Recommendation: keep it, it is small.

## 3. Smallest board

The 100 × 75 mm outline is set by the 10 button ports and the lid's connector block. Without them, the size is set by the edge connectors and the module.

| What sets the size | Notes |
|---|---|
| U1 ESP32-S3-WROOM-1, 18 × 25.5 mm, plus antenna keep-out | Antenna end at the front or back edge (left and right are taken by connectors), no copper under it, no metal within 10 mm, as now |
| **Left edge = inputs:** J1 USB-C (power, BrightSign serial), J2 microSD | Both side-entry through the left wall, as now |
| **Right edge = outputs:** J3 SPK L, J4 SPK R, J5 3.5 mm jack, J6 L G R header if kept | Side-entry through the right wall. **Moved:** on the Button board they come out the back wall. Order along the edge, front to back: J5, J6, J3, J4 (to confirm) |
| Signal flow | Left to right: USB and card in, U1 in the middle, U6 / U2 / U5 next to the outputs they drive, so the I2S and analog traces stay short |
| Audio: U2, U5 (TQFN 3 × 3), U6 (TSSOP-20) and their decoupling | Keep the analog section (U6, FB1, line-out RC) away from the class-D outputs and the antenna |
| Mounting | 4 × M3 now; 2 or 3 × M2.5 may do on a small board |

**Target to try first: about 60 × 45 mm, 2 layers** (*est*, about 36 % of today's area). Altium decides the real number: place the edge connectors and U1 first, then shrink the outline until DRC and the antenna keep-out stop it. A part on the bottom side (passives only) is the next step if it doesn't fit; it costs a second assembly side.

How the files change, following the rule that the enclosure is built from the layout numbers:
- New Altium project `hardware/pcb_peripheral/design/darko_mp3_peripheral.PrjPcb`, made by copying the Button board's schematic sheets without `ButtonPorts.SchDoc`. The Button board's `darko_mp3` project is not touched.
- New `software/tools/board_layout_peripheral.py` with the Peripheral's outline, holes and connector, LED and pinhole positions. The scripts that read `board_layout.py` (`make_board_outline.py`, `make_enclosure.py`, `make_engineering.py`, `make_mockup_prints.py`) take a `--board peripheral` option.
- Peripheral outputs go to their own folders, so the Button board's generated files don't change.

## 4. Electrical

| Parameter | Value |
|---|---|
| Supply | 5 V ± 5 % into J1 (USB-C sink, 5.1 kΩ Rd on CC1/CC2), unchanged |
| Worst-case input current *(est)* | 1.9 A: both amplifiers at full power, Wi-Fi on. The 0.2 A of button LEDs is gone; Wi-Fi only transmits during an update |
| Recommended supply | 5 V / 2 A; 5 V / 3 A for margin at full volume |
| GPIOs used | 3 I2S, 4 microSD, GPIO46 STATUS, USB (19/20). 20 left free |
| UART0 (GPIO43/44) | Free. A future TTL or RS-232 link can use it; no pads unless asked for |

### Power with the BrightSign on J1

J1 is both the 5 V input and the BrightSign's data link. A BrightSign USB-A port is not expected to supply 1.9 A (check the chosen model's rating), so the board needs its power from elsewhere while J1 carries data. Options, in order of preference:

1. **USB-C power + data splitter / injector between the BrightSign and J1:** data from the BrightSign, VBUS from a 5 V / 2 A supply. It must not feed 5 V back into the BrightSign's port. No PCB change.
2. **Separate 5 V input on the board** (2-pin connector or barrel), ORed with J1's VBUS through an ideal diode or a power mux, so J1 can carry data only. Adds about 3 parts and an edge connector, but one cable less to explain.
3. **Limit the amplifiers** in firmware so the board stays inside what the BrightSign port can give. Only if the speakers are small and the volume is low.

This choice changes the PCB (option 2), so it must be made before layout.

## 5. Host link: USB serial from the BrightSign

| Item | Value |
|---|---|
| Physical | BrightSign USB-A → USB-A-to-C cable (or the splitter from §4) → J1 |
| Class | USB CDC-ACM serial, the ESP32-S3's native USB (the `darko_pcb` environment already uses it) |
| Framing | ASCII lines ending in `\n` (`\r\n` accepted), one command per line; baud rate doesn't apply over USB CDC |
| Commands | The existing [serial console](user-guide.md#serial-console) commands: playback, navigation, volume, speed, skip, modes, playlists, tracks, `status`, `errors`, `rescan`. The `buttons`, `led`, `pattern` and `patterns` commands are left out |
| Replies | Every command answers `ok: …` or `error: …`, so a script only needs the first word. Most replies are one line; `help`, `list`, `playlists` and `errors` add indented lines after it |
| Events | Unsolicited lines start with `[`: `[error] E203 …`, `[sd] …`, `[update] …` today; a `[track] end …` line is still to add. A script can ignore them or watch for them |

To check on the chosen BrightSign model before writing firmware:
- that its OS opens a **USB CDC-ACM** device as a serial port (some players only take USB-serial adapters with FTDI or Prolific chips; if so, the fallback is a UART0 header and an adapter, see §4);
- that opening the port doesn't **reset the ESP32-S3**: the native USB serial resets the chip on a particular DTR/RTS sequence, and some hosts toggle those lines when they open a port;
- that the firmware doesn't **stall when nothing reads the port**: set the CDC transmit timeout to 0 so log lines are dropped, not blocking playback, while the BrightSign is booting.

## 6. Firmware

One firmware, one library: the Peripheral is a new PlatformIO environment, not a fork.

```ini
[env:darko_peripheral]
extends = env:darko_pcb
build_flags =
    ${env:darko_pcb.build_flags}
    -DDARKO_PERIPHERAL=1
```

| Change | Where | Status |
|---|---|---|
| Empty button and LED-button tables when `DARKO_PERIPHERAL` is set; no button polling, no LEDC channels | [config.h](../../firmware/Darko_MP3_Firmware_Source/config.h), [main.cpp](../../firmware/Darko_MP3_Firmware_Source/main.cpp) | Done |
| Leave out the `buttons`, `led`, `pattern`, `patterns` console commands; `help` doesn't list them | `commands` (the console gets no button panel); they answer `error: this board has no buttons`. Unit-tested | Done |
| Replies start with `ok` / `error` (already true); add `version` (`ok: version 0.1.0`) and `ping` (`ok: pong`) | `commands`, unit-tested | Done |
| CDC transmit timeout 0 and a 4 KB transmit buffer, so a whole reply fits and nothing blocks when the port isn't read | [main.cpp](../../firmware/Darko_MP3_Firmware_Source/main.cpp) `setupSerial()` | Done, not yet tried on a board |
| BLE never started; Wi-Fi off except during an AP update | [main.cpp](../../firmware/Darko_MP3_Firmware_Source/main.cpp) | The firmware never starts the radio; stays so until the AP update is added |
| Update access point (below) | new `ap_update.cpp` next to [sd_update.cpp](../../firmware/Darko_MP3_Firmware_Source/sd_update.cpp) | To do |
| `AUTOPLAY_ON_BOOT` stays `false`: the BrightSign decides when to play | [config.h](../../firmware/Darko_MP3_Firmware_Source/config.h) | Done (unchanged) |
| `run_tests.py` builds the new environment too | [run_tests.py](../../software/tools/run_tests.py) | Done |

### Firmware update over the access point

Not built on either board yet, so the Peripheral's version can be shared with the Button board.

1. **Start:** the console command `update ap` (from the BrightSign or a PC). The radio is off until then.
2. **Access point:** WPA2, SSID `Darko-MP3-<last 4 hex of the MAC>`, password per unit (printed on the label) or fixed per batch; to decide.
3. **Upload:** a laptop or phone joins and opens `http://192.168.4.1/`, a one-page form that takes `firmware.bin`.
4. **Install:** the image is written to the spare OTA slot through the same code path as the SD-card update, with the same E501–E504 errors. On success the board reboots into the new firmware.
5. **Stop:** after a successful update, on `update stop`, or after 10 minutes with no upload. Wi-Fi is then turned off.
6. STATUS LED: a distinct blink while the access point is up. Playback stops during the update.

## 7. Enclosure

- New, smaller two-part PLA box built from `board_layout_peripheral.py` by `make_enclosure.py --board peripheral`, with the same rules: 2.5 mm walls, heat-set inserts, side-entry connectors through the walls, the antenna keep-out free of screws and metal.
- Openings: USB-C and microSD (with finger recess) in the left wall; SPK L, SPK R, the 3.5 mm jack and L G R in the right wall. Front and back walls have no openings.
- **Plain lid:** no connector block. It keeps the PWR and STATUS windows and the BOOT and RESET pinholes.
- Overlay: product name, PWR / STATUS / BOOT / RESET legends and the connector labels; no button legends.
- The mock-up sheets get a Peripheral set once the layout is fixed.

## 8. Documents and BOMs

- `make_engineering.py --board peripheral` writes the Peripheral's PCB, enclosure and combined BOMs, connections table and specifications under the Peripheral's folders.
- This page becomes the Peripheral's master page when the work starts; the [user guide](user-guide.md) gets a short Peripheral section (no buttons, the command link, the AP update).
- Part number: to assign (the Button board is 20-3000-####).

## 9. Open questions

| # | Question | Blocks |
|---|---|---|
| 1 | Which BrightSign model(s), and do they accept a USB CDC-ACM serial device? | Host link, firmware |
| 2 | Power: splitter/injector, a separate 5 V input, or limited volume (§4)? | PCB layout |
| 3 | Keep J6 (line-out header) and SW2 (BOOT)? | PCB layout |
| 4 | Mounting: 4 × M3 as now, or fewer / smaller? | PCB layout, enclosure |
| 5 | Update AP password: per unit or per batch? | Firmware, label |
| 6 | Part number | Documents |

## 10. Work plan

| Step | Work | Who | Depends on |
|---|---|---|---|
| 1 | Answer the open questions 1–4 | Darko | — |
| 2 | Firmware: `darko_peripheral` env, buttons compiled out, reply format, `version` / `ping`, CDC timeout; tests | Claude | **Done.** Runs on a Button board too (its buttons are ignored) |
| 3 | Check the USB link and reset behaviour on the BrightSign with a Button board running step 2 | Darko | 1, 2 |
| 4 | Altium: new Peripheral project without the button ports; place inputs on the left edge, outputs on the right, then U1; shrink the outline, route, DRC | Darko (GUI), Claude (prep, checks) | 1 |
| 5 | `board_layout_peripheral.py` from the Altium placement; `--board peripheral` in the scripts | Claude | 4 |
| 6 | Enclosure, overlay, BOMs, specifications, mock-up for the Peripheral | Claude | 5 |
| 7 | Update access point (shared with the Button board) | Claude | — |
| 8 | Order Peripheral rev A from Altium | Darko | 4, 6 |
