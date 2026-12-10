// led_shape.h

// Fade shapes for the rise and fall of an LED pattern.

#pragma once

#include <string>

namespace darko {

// Fade shapes for the rise (fade in) and fall (fade out) of a pattern.
enum class Shape {
    Linear,
    EaseIn,    // exponential: slow start, fast finish
    EaseOut,   // exponential: fast start, slow finish ("R-curve")
    EaseInOut, // S-curve
    Bounce,    // settles with decaying bounces
};

float applyShape(Shape s, float t); // t in [0,1] -> [0,1]
bool parseShape(const std::string& name, Shape& out);
const char* shapeName(Shape s);

} // namespace darko
