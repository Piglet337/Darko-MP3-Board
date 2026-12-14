// led_shape.cpp

// Fade shape curves and shape names.

#include "led_shape.h"

#include <cctype>
#include <cmath>

namespace darko {

namespace {

std::string lower(std::string s) {
    for (char& c : s)
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));

    return s;
}

} // namespace

// ---- Shapes ---------------------------------------------------------------

float applyShape(Shape s, float t) {
    if (t <= 0)
        return 0;
    if (t >= 1)
        return 1;

    switch (s) {
    case Shape::Linear:
        return t;
    case Shape::EaseIn:
        return std::pow(2.0f, 10 * t - 10);
    case Shape::EaseOut:
        return 1 - std::pow(2.0f, -10 * t);
    case Shape::EaseInOut:
        return t < 0.5f ? std::pow(2.0f, 20 * t - 10) / 2 : (2 - std::pow(2.0f, -20 * t + 10)) / 2;
    case Shape::Bounce: {
        const float n = 7.5625f;
        const float d = 2.75f;

        if (t < 1 / d)
            return n * t * t;
        if (t < 2 / d) {
            t -= 1.5f / d;
            return n * t * t + 0.75f;
        }
        if (t < 2.5f / d) {
            t -= 2.25f / d;
            return n * t * t + 0.9375f;
        }

        t -= 2.625f / d;

        return n * t * t + 0.984375f;
    }
    }

    return t;
}

bool parseShape(const std::string& name, Shape& out) {
    const std::string n = lower(name);

    if (n == "linear")
        out = Shape::Linear;
    else if (n == "ease-in" || n == "easein" || n == "in" || n == "exponential" || n == "exp")
        out = Shape::EaseIn;
    else if (n == "ease-out" || n == "easeout" || n == "out" || n == "r-curve")
        out = Shape::EaseOut;
    else if (n == "ease-in-out" || n == "easeinout" || n == "in-out" || n == "s-curve" || n == "s")
        out = Shape::EaseInOut;
    else if (n == "bounce")
        out = Shape::Bounce;
    else
        return false;

    return true;
}

const char* shapeName(Shape s) {
    switch (s) {
    case Shape::EaseIn:
        return "ease-in";
    case Shape::EaseOut:
        return "ease-out";
    case Shape::EaseInOut:
        return "ease-in-out";
    case Shape::Bounce:
        return "bounce";
    case Shape::Linear:
        break;
    }

    return "linear";
}

} // namespace darko
