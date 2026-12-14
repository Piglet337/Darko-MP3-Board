// error_log.cpp

// Recording errors: keep the most recent, count all, call the handler.

#include "error_log.h"

namespace darko {

void ErrorLog::record(const Error& error, uint32_t nowMs) {
    if (error.ok())
        return;

    const LoggedError entry{error, nowMs};

    total_++;

    recent_.push_back(entry);

    while (recent_.size() > capacity_)
        recent_.pop_front();

    if (handler_)
        handler_(entry);
}

void ErrorLog::clear() {
    recent_.clear();

    total_ = 0;
}

} // namespace darko
