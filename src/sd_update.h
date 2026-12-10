// sd_update.h

// Firmware update from the microSD card (/firmware.bin).

#pragma once

#include <FS.h>

#include "error.h"

namespace sdupdate {

enum class Result {
    NoFile,  // nothing to do
    Updated, // new image written and set as boot partition; restart now
    Failed,  // file present but unusable; current firmware keeps running
};

/* Flashes `path` from `fs` into the inactive OTA slot.
 *
 * The file is renamed before flashing so a successful update is not
 * re-applied on every boot:
 *   firmware.bin -> firmware.bin.inprogress -> firmware.bin.applied
 *     -> firmware.bin.failed
 * If the card cannot be written (e.g. adapter lock switch), nothing is
 * flashed. A power cut mid-update leaves the old firmware booting and the
 * image as *.inprogress; rename it back to firmware.bin to retry. */
Result applyFromSd(fs::FS& fs, const char* path, darko::Error& error); // error set when Failed

} // namespace sdupdate
