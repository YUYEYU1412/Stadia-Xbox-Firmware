#ifndef STADIA_RATE_H
#define STADIA_RATE_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

enum {
    STADIA_HID_INPUT_MIN_SIZE = 10,
    STADIA_HID_RUMBLE_SIZE = 5,
    STADIA_RATE_COUNT = 3,
};

typedef struct {
    uint8_t period_ms;
    uint8_t high_speed_interval;
    uint8_t full_speed_interval;
    uint8_t feedback_intensity;
} StadiaReportRate;

extern const StadiaReportRate stadia_report_rates[STADIA_RATE_COUNT];

// Hotkey state for the rate chord (Stadia/Guide + D-pad up/down), plain HID passthrough.
typedef struct {
    bool rate_chord;
    bool suppress_guide;
    volatile uint8_t rate_index;
} StadiaRateMode;

typedef enum {
    STADIA_PASS_HID,        // send the HID report through unchanged
    STADIA_RATE_UP,         // chord requests next higher rate
    STADIA_RATE_DOWN,       // chord requests next lower rate
} StadiaRateAction;

// Inspect one inbound HID report; update chord latches and strip the hotkey
// buttons from the writable copy while the chord is held.
StadiaRateAction stadia_rate_step(StadiaRateMode *mode, uint8_t *hid, size_t size);

#endif
