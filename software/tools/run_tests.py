"""Full test run: format check, then unit tests and firmware builds in both code styles.

    python software/tools/run_tests.py          format check + (tests + ESP32 builds) in standard and house style
    python software/tools/run_tests.py --quick  format check + unit tests only, both styles

1. `format_code.py --check`: the committed (standard) formatting is enforced.
   `make_enclosure.py --check`: the board placement still fits the enclosure.
2. Standard style: the project as it is.
3. House style: a copy of the project, formatted with `format_code.py --style house`,
   to prove the optional style changes layout only, never behaviour.

Exits 1 if any step fails. Unit tests need a host GCC; if gcc isn't on PATH, the
WinLibs copy installed by winget is used.
"""

import glob
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COPY = ["firmware", "software", ".editorconfig"]
FIRMWARE = "firmware"  # the PlatformIO project
WINLIBS = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\BrechtSanders.WinLibs.*\mingw64\bin")


def env_with_gcc():
    env = dict(os.environ)
    if not shutil.which("gcc"):
        found = sorted(glob.glob(WINLIBS))
        if found:
            env["PATH"] = env["PATH"] + os.pathsep + found[-1]
    return env


def run(label, cmd, cwd, env):
    print("== " + label, flush=True)
    start = time.time()
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    ok = result.returncode == 0
    summary = [line for line in result.stdout.splitlines() if "test cases" in line or "SUCCESS" in line]
    for line in summary[-3:]:
        print("   " + line.strip("= "))
    if not ok:
        print(result.stdout[-4000:])
        print(result.stderr[-2000:])
    print("   {} ({:.0f} s)".format("ok" if ok else "FAILED", time.time() - start), flush=True)
    return ok


def check_style(project, env, quick):
    pio = [sys.executable, "-m", "platformio"]
    ok = run("unit tests", pio + ["test", "-e", "native", "-d", project], project, env)
    if not quick:
        ok &= run(
            "ESP32 builds",
            pio + ["run", "-e", "esp32s3", "-e", "darko_pcb", "-e", "darko_peripheral", "-d", project],
            project,
            env,
        )
    return ok


def main():
    quick = "--quick" in sys.argv[1:]
    env = env_with_gcc()
    results = {}

    results["format check"] = run(
        "format check (standard)", [sys.executable, "software/tools/format_code.py", "--check"], ROOT, env
    )

    results["enclosure fit"] = run(
        "enclosure fit check", [sys.executable, "software/tools/make_enclosure.py", "--check"], ROOT, env
    )

    print("\n## standard style")
    results["standard style"] = check_style(os.path.join(ROOT, FIRMWARE), env, quick)

    print("\n## house style (a formatted copy)")
    work = tempfile.mkdtemp(prefix="darko_house_")
    try:
        for name in COPY:
            src = os.path.join(ROOT, name)
            dst = os.path.join(work, name)
            if os.path.isdir(src):
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".pio", "bin", "__pycache__"))
            elif os.path.exists(src):
                shutil.copy2(src, dst)
        ok = run(
            "format (house)",
            [sys.executable, os.path.join(work, "software", "tools", "format_code.py"), "--style", "house"],
            work,
            env,
        )
        results["house style"] = ok and check_style(os.path.join(work, FIRMWARE), env, quick)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("\n## summary")
    for name, ok in results.items():
        print("   {:<16} {}".format(name, "ok" if ok else "FAILED"))
    sys.exit(0 if all(results.values()) else 1)


if __name__ == "__main__":
    main()
