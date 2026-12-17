# Darko MP3 Board: required software

Everything a computer needs to build the firmware, run the tests and regenerate the drawings, and the script that installs it. The scripts themselves are described in [tools](tools.md).

## Setting up a new computer (setup.ps1)

After cloning, run this once from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

[setup.ps1](../../setup.ps1) checks every requirement below and offers to install what's missing. Then it:
- enables the pre-commit hook (`core.hooksPath = software/githooks`) and long paths;
- hides the dotfiles that must stay at the root (`.gitignore`, `.gitattributes`, `.editorconfig`) in Explorer and VS Code;
- downloads the PlatformIO toolchains for every environment in `firmware/platformio.ini`;
- runs the full test run, which builds `firmware/bin/`.

Every path in the project is relative to the clone, so nothing is rewritten.

Options:
- `-CheckOnly` reports what's installed and what's missing, and changes nothing.
- `-Quick` runs the unit tests without the firmware builds.
- `-SkipTests` sets everything up but doesn't run the tests.
- `-Yes` installs without asking.

## Requirements

| Software | Version | Needed for | Installed by setup.ps1 |
|---|---|---|---|
| Git | any | cloning, the pre-commit hook | winget `Git.Git` |
| Python | 3.10 or later | every script in `software/tools/` | winget `Python.Python.3.13` |
| PlatformIO Core | latest | building the firmware, running the unit tests | `pip install platformio` |
| Black | latest | formatting `software/tools/*.py` (config: `software/pyproject.toml`) | `pip install black` |
| Markdown | latest | the HTML copies of the docs (`export_html.py`) | `pip install markdown` |
| WinLibs GCC (MinGW-w64, UCRT) | latest | compiling the unit tests on the PC | winget `BrechtSanders.WinLibs.POSIX.UCRT` |
| clang-format | 23 | formatting the C/C++ (config: `firmware/.clang-format`) | bundled with the VS Code C/C++ extension, or winget `LLVM.LLVM` |
| CadQuery | latest, optional | the enclosure STEP/STL exports and interference check (`make_enclosure.py`) | `pip install cadquery` |
| PyMuPDF, and Chrome or Edge | latest, optional | the [mock-up](mockup.md) PDFs (`make_mockup_prints.py`) | `pip install pymupdf`; the browser is already there |
| VS Code + PlatformIO IDE | latest, optional | editing, building and flashing from the IDE (open `firmware/`) | winget `Microsoft.VisualStudioCode` |
| Altium Designer | 25 | editing the schematic and PCB (`hardware/pcb/design/`) | no: licensed, installed by hand |
| KiCad | 10, optional | only to rerun the frozen rev A scripts (`make_pcb.py`, `make_altium_import.py`) | no |

The firmware libraries are installed by PlatformIO, not by hand: see [required libraries](required-libraries.md).
