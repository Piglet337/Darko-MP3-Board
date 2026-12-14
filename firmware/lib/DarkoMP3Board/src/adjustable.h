// adjustable.h

/* A ranged number setting (value, min, max, step, default) used for volume, speed, skip amount and LED
 * brightness. */

#pragma once

namespace darko {

/* A setting with a current value, min, max, step ("interval") and default.
 * Used for volume, playback speed and skip amount. */
class Adjustable {
public:
    Adjustable(float min, float max, float step, float defaultValue);

    float value() const { return value_; }
    float min() const { return min_; }
    float max() const { return max_; }
    float step() const { return step_; }
    float defaultValue() const { return default_; }

    float set(float v);
    float up();
    float down();
    float reset();

    bool setMin(float v);
    bool setMax(float v);
    bool setStep(float v);
    bool setDefault(float v);

private:
    float value_ = 0;
    float min_ = 0;
    float max_ = 0;
    float step_ = 0;
    float default_ = 0;
};

} // namespace darko
