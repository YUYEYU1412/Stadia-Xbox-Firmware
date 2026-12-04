#include "stadia_rate.h"

enum {
    STADIA_INPUT_REPORT = 3,
    STADIA_GUIDE_MASK = 0x10,
    STADIA_HAT_UP = 0,
    STADIA_HAT_DOWN = 4,
    STADIA_HAT_NEUTRAL = 8,
};

// In high-speed USB the interval is exponent-encoded in microframes.
const StadiaReportRate stadia_report_rates[STADIA_RATE_COUNT] = {
    {4, 6, 4, 38},  // 250 Hz
    {2, 5, 2, 82},  // 500 Hz
    {1, 4, 1, 145}, // 1000 Hz
};

StadiaRateAction stadia_rate_step(StadiaRateMode *mode, uint8_t *hid, size_t size)
{
    if (size < STADIA_HID_INPUT_MIN_SIZE || hid[0] != STADIA_INPUT_REPORT) {
        return STADIA_PASS_HID;
    }

    bool guide = (hid[2] & STADIA_GUIDE_MASK) != 0;
    uint8_t hat = hid[1] & 0x0f;
    bool chord = guide && (hat == STADIA_HAT_UP || hat == STADIA_HAT_DOWN);
    bool pressed = chord && !mode->rate_chord;
    mode->rate_chord = chord;
    mode->suppress_guide = guide && (chord || mode->suppress_guide);

    // Strip the hotkey buttons from the report while the chord is held, so the
    // Guide / D-pad presses do not leak to the game as ordinary inputs.
    if (mode->suppress_guide) hid[2] &= (uint8_t)~STADIA_GUIDE_MASK;
    if (chord) hid[1] = (hid[1] & 0xf0) | STADIA_HAT_NEUTRAL;

    if (!pressed) return STADIA_PASS_HID;
    if (hat == STADIA_HAT_UP && mode->rate_index < STADIA_RATE_COUNT - 1)
        return STADIA_RATE_UP;
    if (hat == STADIA_HAT_DOWN && mode->rate_index > 0)
        return STADIA_RATE_DOWN;
    return STADIA_PASS_HID;
}
