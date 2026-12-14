# Darko MP3 Board: TDD workflow

Features in the player logic ([DarkoMP3Board library](darko-mp3-board-library.md)) are built test-first. The library has no Arduino dependencies, so its tests compile and run on the PC in seconds, without a board. The test suites themselves are described in [tests](tests.md).

## The loop

1. **Red.** Write a test for the behaviour you want, in the suite for that module (`firmware/tests/test_<module>/test_main.cpp`), or in a new `test_<module>/` folder for a new module. Run it and watch it fail, for the reason you expect:
   ```powershell
   cd firmware
   pio test -e native -f test_<module>
   ```
2. **Green.** Write the least code in `firmware/lib/DarkoMP3Board/src/` that makes it pass. Run the suite again.
3. **Refactor.** Tidy the code and the test with every test passing: `pio test -e native` runs all of them.
4. **Format and check everything** before committing (the pre-commit hook refuses unformatted code):
   ```powershell
   python software/tools/format_code.py
   python software/tools/run_tests.py
   ```
   `run_tests.py` also builds both ESP32 environments, so a change that compiles on the PC but not on the ESP32 is caught here.

## Rules of thumb

- One behaviour per test, named for it (`next_wraps_to_first_track`), registered with `RUN_TEST` in the suite's `main`.
- Hardware stays out of the library. The ESP32 parts (`firmware/Darko_MP3_Firmware_Source/`) sit behind interfaces such as `AudioBackend`; the tests use fakes like [fake_backend.h](../../firmware/tests/support/fake_backend.h) instead.
- Time and randomness are passed in (`now`, a random source), so tests can set them.
- A bug gets a failing test first, then the fix.
- Glue in `firmware/Darko_MP3_Firmware_Source/` stays thin: if it needs logic, move the logic into the library and test it there.
