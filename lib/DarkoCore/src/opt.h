// opt.h

// An optional value: "has" says whether it was given. Used for partial updates and per-track overrides.

#pragma once

namespace darko {

template <typename T> struct Opt {
    T value{};
    bool has = false;

    Opt() = default;
    Opt(T v) : value(v), has(true) {} // NOLINT(google-explicit-constructor)
};

} // namespace darko
