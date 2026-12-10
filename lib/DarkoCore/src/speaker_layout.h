// speaker_layout.h

// Mono/stereo speaker output and the channel mixer that fits any WAV channel count onto it.

#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

namespace darko {

// Speaker output: one I2S port, one MAX98357A (mono) or two (stereo L/R).
enum class Layout { Mono, Stereo };

bool parseLayout(const std::string& s, Layout& out); // mono | stereo
const char* layoutName(Layout l);
size_t layoutChannels(Layout l);

// outputs x inputs gain matrix.
class MixMatrix {
public:
    MixMatrix(size_t inputs = 1, size_t outputs = 1) : in_(inputs), out_(outputs), g_(inputs * outputs, 0.0f) {}
    size_t inputs() const { return in_; }
    size_t outputs() const { return out_; }
    float at(size_t out, size_t in) const { return g_[out * in_ + in]; }
    void set(size_t out, size_t in, float v) { g_[out * in_ + in] = v; }

private:
    size_t in_;
    size_t out_;
    std::vector<float> g_;
};

/* Maps a source with `sourceChannels` onto the layout. Sources: 1 mono,
 * 2 stereo, 4 quad, 6 = 5.1, 8 = 7.1 (WAV channel order), anything else =
 * stems alternating L/R (e.g. multitrack .mogg). Surround is downmixed
 * ITU-style (centre and rears at -3 dB, LFE dropped); every output row is
 * scaled so its gains sum to at most 1, so the mix never clips. */
MixMatrix makeMix(size_t sourceChannels, Layout layout);

// One frame: in[inputs] -> out[outputs], saturating to int16.
void mixFrame(const MixMatrix& m, const int16_t* in, int16_t* out);

} // namespace darko
