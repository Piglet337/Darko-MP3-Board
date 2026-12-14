"""PlatformIO post-build step: copy the built images to firmware/bin/.

bin/firmware.bin          the app image: copy it to the root of the microSD card to update a board
bin/<env>/                everything needed to flash a blank board over USB (for a manufacturer):
  bootloader.bin, partitions.bin, boot_app0.bin, firmware.bin and flash.txt (offsets, esptool command)
"""

import os
import shutil

Import("env")  # noqa: F821  (provided by PlatformIO/SCons)


def copy_firmware(source, target, env):
    out_dir = os.path.join(env.subst("$PROJECT_DIR"), "bin")
    flash_dir = os.path.join(out_dir, env.subst("$PIOENV"))
    os.makedirs(flash_dir, exist_ok=True)
    app = str(target[0])
    shutil.copyfile(app, os.path.join(out_dir, "firmware.bin"))
    print(f"SD-card update image written to {os.path.join(out_dir, 'firmware.bin')}")

    # Flash layout from the platform: [(offset, image), ...] plus the app at its offset
    images = [(offset, env.subst(path)) for offset, path in env.get("FLASH_EXTRA_IMAGES", [])]
    images.append((env.subst("$ESP32_APP_OFFSET") or "0x10000", app))
    args = []
    for offset, path in images:
        if not os.path.isfile(path):
            print(f"Flash set: {os.path.basename(path)} not built yet, skipped")
            continue
        shutil.copyfile(path, os.path.join(flash_dir, os.path.basename(path)))
        args.append(f"{offset} {os.path.basename(path)}")
    chip = env.BoardConfig().get("build.mcu", "esp32s3")
    with open(os.path.join(flash_dir, "flash.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(
            f"Darko MP3 Board firmware, environment {env.subst('$PIOENV')}, chip {chip}.\n"
            "Flash a blank board over USB-C (hold BOOT, tap RESET, release BOOT if it doesn't connect):\n\n"
            f"esptool.py --chip {chip} write_flash -z " + " ".join(args) + "\n"
        )
    print(f"Flash set written to {flash_dir}")


env.AddPostAction("$BUILD_DIR/${PROGNAME}.bin", copy_firmware)  # noqa: F821
