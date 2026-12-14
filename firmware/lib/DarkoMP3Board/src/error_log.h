// error_log.h

/* Error handling: every error the board hits is recorded here, counted, kept (the most recent ones) for
 * the "errors" console command, and passed to a handler (the serial log on the board). */

#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <functional>

#include "error.h"

namespace darko {

struct LoggedError {
    Error error;
    uint32_t atMs; // ms since boot
};

class ErrorLog {
public:
    using Handler = std::function<void(const LoggedError&)>;

    explicit ErrorLog(size_t capacity = 16) : capacity_(capacity) {}

    void setHandler(Handler handler) { handler_ = std::move(handler); }

    // Records an error (ignored if it is "no error") and calls the handler.
    void record(const Error& error, uint32_t nowMs);
    void clear();

    const std::deque<LoggedError>& recent() const { return recent_; } // oldest first
    uint32_t total() const { return total_; }                         // errors since boot or clear()
    Error last() const { return recent_.empty() ? Error() : recent_.back().error; }

private:
    std::deque<LoggedError> recent_;
    Handler handler_;
    size_t capacity_;
    uint32_t total_ = 0; // errors
};

} // namespace darko
