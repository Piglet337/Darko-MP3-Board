"""PlatformIO post-build step: copy the app image to release/firmware.bin.

That file is what goes in the root of the microSD card to update the board.
"""

import os
import shutil

Import("env")  # noqa: F821  (provided by PlatformIO/SCons)


def copy_firmware(source, target, env):
    out_dir = os.path.join(env.subst("$PROJECT_DIR"), "release")
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, "firmware.bin")
    shutil.copyfile(str(target[0]), dest)
    print(f"SD-card update image written to {dest}")


env.AddPostAction("$BUILD_DIR/${PROGNAME}.bin", copy_firmware)  # noqa: F821
