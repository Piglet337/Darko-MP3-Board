# Darko MP3 Board: audio sources with a BrightSign

The board can be used on its own or next to a BrightSign player. These are the three ways it can get its audio, in order of preference. Only option 3 works with the current firmware. Options 1 and 2 are not built yet, and the BrightSign side hasn't been checked against a particular model.

| | Option | Where the audio lives | Who plays it | Board hardware | Firmware needed |
|---|---|---|---|---|---|
| 1 | **Ideal:** played by the BrightSign | On the BrightSign | The BrightSign, through its own audio output | No change | Send button presses to the BrightSign, and drive the LEDs from it |
| 2 | **Else:** uploaded by the BrightSign | Copied by the BrightSign to the board's microSD card over USB | The board | No change to the board; power for J1 to work out | Show the card as a USB drive (no Wi-Fi server), then rescan it |
| 3 | **Alternative:** stored on the card | Put on the card by hand; the BrightSign uploads nothing | The board | No change | None: this is how the board works today |

## 1. Audio stored on the BrightSign and played there

The BrightSign plays the sound itself. The board becomes the button and LED controller: it reports presses and holds to the BrightSign and lights the LEDs as the BrightSign tells it. The board's amplifiers, DAC and card aren't used for playback.

- **Link:** UDP messages over Wi-Fi (the module's 2.4 GHz radio) are the likely choice. USB serial over J1 is the alternative, if the BrightSign model accepts a USB CDC serial device. Both need checking on the chosen model.
- **Audio into the board isn't possible:** the board has no line or digital audio input, and every usable GPIO is already taken ([hardware](hardware.md)). The BrightSign's audio has to go to the speakers directly.
- **Open questions:** which BrightSign model and firmware; the message format for presses and LED commands; whether the board still needs its own outputs in this setup.

## 2. Audio uploaded to the board's microSD card

The BrightSign keeps the master copy of the audio and copies it to the board, which then plays it as in option 3.

- **No Wi-Fi server:** the board doesn't run an upload server.
- **Link:** USB, through J1. The ESP32-S3's native USB shows the microSD card to the BrightSign as a USB drive (mass storage, alongside the serial console). The BrightSign copies the files onto it like any USB stick. When the BrightSign ejects the drive, the board rescans the card.
- **One user of the card at a time:** while the BrightSign has the drive, the board can't read the card without corrupting it. The board stops playback until the drive is ejected.
- **Power:** J1 is also the board's 5 V input, and the board needs 5 V / 2 A or more. A BrightSign USB port probably can't supply that, so the board needs another way to get power while J1 carries data (for example a USB-C power injector). This needs checking.
- **Upload time:** a 16-bit, 44.1 kHz stereo WAV is about 10 MB a minute. USB full speed into an SPI-mode card is likely to run at well under 1 MB/s, so a long set of tracks takes minutes to copy. Mono or a lower sample rate cuts this.
- **Open questions:** whether the chosen BrightSign model can write files to a USB drive from its script; how the board is powered; when uploads happen (at start-up, on a schedule, on a change).

## 3. Audio stored directly on the card

The audio is put on the microSD card by hand and the BrightSign doesn't touch it. The board works on its own, as described in the [user guide](user-guide.md). The BrightSign can still send commands to the board in this setup, over the same link as option 1, but no files.

## What the options share

- Options 1 and 2 both need a link between the board and the BrightSign, so choosing it comes first. If both use USB (serial for commands, the drive for files), one cable does both jobs and the board needs no Wi-Fi for audio.
- The Wi-Fi radio is already planned for firmware updates ([enclosure](enclosure.md): the antenna keep-out and the "don't mount on metal" rule).
