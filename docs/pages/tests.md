# Darko MP3 Board: unit tests

The unit tests for the player logic, in `firmware/tests/`. They run on the PC, not the board. How to write them: [TDD workflow](tdd-workflow.md).

`python software/tools/run_tests.py` is the full test run: the format check, then the unit tests and the three ESP32 builds (`esp32s3`, `darko_pcb`, `darko_peripheral`) in the standard style and again in house style (on a formatted copy). `--quick` skips the builds. A pre-commit hook (`software/githooks/pre-commit`; enable once per clone with `git config core.hooksPath software/githooks`) blocks commits that aren't formatted.

Features are built test-first. Write the failing test in `firmware/tests/test_<module>/`, then make it pass. The tests run on the PC and need a host GCC. On Windows, install WinLibs (`winget install BrechtSanders.WinLibs.POSIX.UCRT`; `setup.ps1` offers to add its `mingw64\bin` folder to PATH). From `firmware/`:
```powershell
cd firmware
pio test -e native                    # every suite
pio test -e native -f test_player      # one suite
```

## Layout

- `firmware/tests/test_<module>/test_main.cpp`: one suite per library module, using Unity (`RUN_TEST`).
- `firmware/tests/support/`: shared fakes, such as [fake_backend.h](../../firmware/tests/support/fake_backend.h) for the audio backend.

Suites: `test_adjustable`, `test_audio_format`, `test_button_detector`, `test_buttons`, `test_commands`, `test_error`, `test_led_pattern`, `test_leds`, `test_library`, `test_panel_commands`, `test_player`, `test_playlist`, `test_speaker_layout`, `test_track`.
