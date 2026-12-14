# Darko MP3 Board

An ESP32-S3 audio player: it plays the `.wav` files on a microSD card through speakers and a line output, with 10 LED buttons, a serial console and firmware updates from the card. This repository holds the PCB, the 3D-printed enclosure, the firmware, and the tools that build and document them.

**Start here: [docs/MASTER.md](docs/MASTER.md)**. It describes the project and links every page.

| Folder | What | Documentation |
|---|---|---|
| [hardware/](hardware/) | PCB (Altium Designer 25), enclosure, bills of materials | [Hardware](docs/pages/hardware.md), [PCB](docs/pages/pcb.md), [Enclosure](docs/pages/enclosure.md) |
| [firmware/](firmware/) | The PlatformIO project: ESP32 glue, the player library, unit tests | [Firmware](docs/pages/firmware.md), [User guide](docs/pages/user-guide.md) |
| [software/](software/) | Scripts for tests, formatting, drawings and documents | [Tools](docs/pages/tools.md), [Required software](docs/pages/required-software.md) |
| [docs/](docs/) | Every document, diagram and image | [Master](docs/MASTER.md) |

## Setting up a computer

After cloning, run this once from the repository root. It checks and installs the requirements, then builds and tests everything:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

Details and options: [Required software](docs/pages/required-software.md).
