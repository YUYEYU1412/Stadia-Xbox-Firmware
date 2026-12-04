#ifndef STADIA_DZ_H
#define STADIA_DZ_H

#include <stddef.h>
#include <stdint.h>

// Stock Stadia input report layout (report id 3):
//   [4] LX  [5] LY  [6] RX  [7] RY   8-bit, 1..255, centre 128
//   [8] LT  [9] RT                   8-bit, 0 = released
enum {
    STADIA_DZ_LEFT_X = 4,
    STADIA_DZ_LEFT_Y = 5,
    STADIA_DZ_RIGHT_X = 6,
    STADIA_DZ_RIGHT_Y = 7,
    STADIA_DZ_CENTRE = 128,
    STADIA_DZ_FULL = 127,
};

// Stick geometry mode, selected at build time:
//   STADIA_DZ_MODE_NONE (0)  no stick processing at all (pure passthrough).
//   STADIA_DZ_MODE_A   (1)  radial dead zone + stretch back to a 127 circle.
//                           Direction preserved, but the square envelope is
//                           rounded off at the corners.
//   STADIA_DZ_MODE_B   (2)  plain radial dead zone, no stretch. Keeps the
//                           stock square envelope and slope; the centre travel
//                           inside the dead zone is eaten.
//   STADIA_DZ_MODE_C   (3)  ikun-style square-boundary stretch. Keeps the
//                           square envelope and restores the centre travel.
enum {
    STADIA_DZ_MODE_NONE = 0,
    STADIA_DZ_MODE_A = 1,
    STADIA_DZ_MODE_B = 2,
    STADIA_DZ_MODE_C = 3,
};

#ifndef STADIA_DZ_MODE
#define STADIA_DZ_MODE 1
#endif

// Radial dead zone in raw report counts (0..20). Radius at which the stick is
// treated as fully deflected.
#ifndef STADIA_DZ_RADIUS
#define STADIA_DZ_RADIUS 15
#endif
#ifndef STADIA_DZ_FULL_RADIUS
#define STADIA_DZ_FULL_RADIUS 127
#endif

// Rewrite the two stick pairs in place. Reports other than id 3 are ignored,
// and triggers ([8], [9]) are deliberately left untouched.
void stadia_dz_apply(uint8_t *hid, size_t size);

#endif
