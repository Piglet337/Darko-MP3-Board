// sd_update.cpp

/* Applies /firmware.bin from the SD card with the Update (OTA) library and renames the file to record
 * the result. */

#include "sd_update.h"

#include <Arduino.h>
#include <Update.h>

namespace sdupdate {
namespace {

bool replaceRename(fs::FS& fs, const String& from, const String& to) {
    if (fs.exists(to))
        fs.remove(to);

    return fs.rename(from, to);
}

Result fail(fs::FS& fs, const String& working, const String& base, darko::Error& out, const darko::Error& why) {
    out = why;

    replaceRename(fs, working, base + ".failed");

    return Result::Failed;
}

} // namespace

Result applyFromSd(fs::FS& fs, const char* path, darko::Error& error) {
    if (!fs.exists(path))
        return Result::NoFile;

    const String base(path);
    const String working = base + ".inprogress";

    /* Prove the card is writable before touching flash, otherwise a good
	 * image would be re-flashed on every boot. */
    if (!replaceRename(fs, base, working)) {
        error = darko::Error(darko::ErrorCode::SdReadOnly, "firmware update skipped");

        return Result::Failed;
    }

    File f = fs.open(working, FILE_READ);

    if (!f || f.isDirectory())
        return fail(fs, working, base, error, darko::Error(darko::ErrorCode::FileOpenFailed, path));

    const size_t size = f.size();

    Serial.printf("[update] found %s (%u bytes), flashing...\n", path, (unsigned)size);

    if (size == 0) {
        f.close();
        return fail(fs, working, base, error, darko::Error(darko::ErrorCode::UpdateEmptyImage));
    }

    if (!Update.begin(size, U_FLASH)) {
        f.close();

        return fail(fs, working, base, error, darko::Error(darko::ErrorCode::UpdateBeginFailed, Update.errorString()));
    }

    const size_t written = Update.writeStream(f);

    f.close();

    if (written != size) {
        Update.abort();

        return fail(fs, working, base, error,
                    darko::Error(darko::ErrorCode::UpdateShortWrite,
                                 std::to_string(written) + " of " + std::to_string(size) + " bytes"));
    }

    /* end(true) validates the image (magic, chip type, checksum/SHA) and only
	 * then switches the boot partition. */
    if (!Update.end(true))
        return fail(fs, working, base, error, darko::Error(darko::ErrorCode::UpdateInvalidImage, Update.errorString()));

    replaceRename(fs, working, base + ".applied");
    Serial.println("[update] success");

    return Result::Updated;
}

} // namespace sdupdate
