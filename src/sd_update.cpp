#include "sd_update.h"

#include <Arduino.h>
#include <Update.h>

namespace sdupdate {
namespace {

bool replaceRename(fs::FS& fs, const String& from, const String& to) {
  if (fs.exists(to)) fs.remove(to);
  return fs.rename(from, to);
}

Result fail(fs::FS& fs, const String& working, const String& base, const char* why) {
  Serial.printf("[update] FAILED: %s\n", why);
  replaceRename(fs, working, base + ".failed");
  return Result::Failed;
}

}  // namespace

Result applyFromSd(fs::FS& fs, const char* path) {
  if (!fs.exists(path)) return Result::NoFile;

  const String base(path);
  const String working = base + ".inprogress";

  // Prove the card is writable before touching flash, otherwise a good
  // image would be re-flashed on every boot.
  if (!replaceRename(fs, base, working)) {
    Serial.println("[update] SD card is read-only; skipping update");
    return Result::Failed;
  }

  File f = fs.open(working, FILE_READ);
  if (!f || f.isDirectory()) return fail(fs, working, base, "cannot open image");

  const size_t size = f.size();
  Serial.printf("[update] found %s (%u bytes), flashing...\n", path, (unsigned)size);
  if (size == 0) {
    f.close();
    return fail(fs, working, base, "image is empty");
  }

  if (!Update.begin(size, U_FLASH)) {
    f.close();
    return fail(fs, working, base, Update.errorString());
  }

  const size_t written = Update.writeStream(f);
  f.close();
  if (written != size) {
    Update.abort();
    return fail(fs, working, base, "short write");
  }

  // end(true) validates the image (magic, chip type, checksum/SHA) and only
  // then switches the boot partition.
  if (!Update.end(true)) return fail(fs, working, base, Update.errorString());

  replaceRename(fs, working, base + ".applied");
  Serial.println("[update] success");
  return Result::Updated;
}

}  // namespace sdupdate
