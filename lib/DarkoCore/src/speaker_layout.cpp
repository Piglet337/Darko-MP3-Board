// speaker_layout.cpp

// Channel mixing matrices (downmixing without clipping) and per-frame mixing.

#include "speaker_layout.h"

#include <cmath>

namespace darko {

namespace {

enum Side { Left, Right, Both, Drop };
const float kMinus3dB = 0.7071f;

struct Route {
    Side side;
    float gain;
};

// Where each source channel goes on a stereo pair.
std::vector<Route> sourceRoutes(size_t n) {
    const Route L{Left, 1};
    const Route R{Right, 1};
    const Route C{Both, kMinus3dB};
    const Route LFE{Drop, 0};
    const Route RL{Left, kMinus3dB};
    const Route RR{Right, kMinus3dB};

    switch (n) {
    case 1:
        return {{Both, 1}};
    case 2:
        return {L, R};
    case 4:
        return {L, R, RL, RR};
    case 6:
        return {L, R, C, LFE, RL, RR};
    case 8:
        return {L, R, C, LFE, RL, RR, RL, RR};
    default:
        break;
    }

    std::vector<Route> r;

    for (size_t i = 0; i < n; i++)
        r.push_back(i % 2 == 0 ? L : R);

    return r;
}

} // namespace

bool parseLayout(const std::string& s, Layout& out) {
    if (s == "mono")
        out = Layout::Mono;
    else if (s == "stereo")
        out = Layout::Stereo;
    else
        return false;

    return true;
}

const char* layoutName(Layout l) { return l == Layout::Mono ? "mono" : "stereo"; }

size_t layoutChannels(Layout l) { return l == Layout::Mono ? 1 : 2; }

MixMatrix makeMix(size_t sourceChannels, Layout layout) {
    if (sourceChannels == 0)
        sourceChannels = 1;

    const std::vector<Route> routes = sourceRoutes(sourceChannels);
    MixMatrix m(routes.size(), layoutChannels(layout));

    for (size_t i = 0; i < routes.size(); i++) {
        const Route& r = routes[i];

        if (r.side == Drop)
            continue;

        if (layout == Layout::Mono) {
            m.set(0, i, r.gain);
        } else {
            if (r.side == Left || r.side == Both)
                m.set(0, i, r.gain);
            if (r.side == Right || r.side == Both)
                m.set(1, i, r.gain);
        }
    }
    if (sourceChannels == 1 && layout == Layout::Stereo) { // mono source: full level on both speakers

        m.set(0, 0, 1);
        m.set(1, 0, 1);
    }
    for (size_t o = 0; o < m.outputs(); o++) {
        float sum = 0;

        for (size_t i = 0; i < m.inputs(); i++)
            sum += std::fabs(m.at(o, i));
        if (sum > 1.0f)
            for (size_t i = 0; i < m.inputs(); i++)
                m.set(o, i, m.at(o, i) / sum);
    }

    return m;
}

void mixFrame(const MixMatrix& m, const int16_t* in, int16_t* out) {
    for (size_t o = 0; o < m.outputs(); o++) {
        float acc = 0;

        for (size_t i = 0; i < m.inputs(); i++)
            acc += m.at(o, i) * in[i];

        const long v = std::lround(acc);
        out[o] = static_cast<int16_t>(v > 32767 ? 32767 : v < -32768 ? -32768 : v);
    }
}

} // namespace darko
