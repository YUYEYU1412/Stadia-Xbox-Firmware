#include "stadia_dz.h"

#if STADIA_DZ_MODE == 0

// Mode none: the stick is handed through unchanged; keep an empty symbol so the
// call sites link without any conditional compilation on their side.
void stadia_dz_apply(uint8_t *hid, size_t size)
{
    (void)hid;
    (void)size;
}

#else

#define DZ_RADIUS ((int32_t)STADIA_DZ_RADIUS)
#define DZ_FULL ((int32_t)STADIA_DZ_FULL_RADIUS)
#define DZ_SPAN (DZ_FULL - DZ_RADIUS)

#if STADIA_DZ_MODE != 2

// Integer square root of a value below 2^16, bit-by-bit (no library calls).
static uint32_t isqrt(uint32_t value)
{
    uint32_t remainder = 0;
    uint32_t root = 0;

    for (int i = 0; i < 16; ++i) {
        root <<= 1;
        remainder = (remainder << 2) | (value >> 30);
        value <<= 2;
        if (root < remainder) {
            remainder -= root + 1;
            root += 2;
        }
    }
    return root >> 1;
}

static int32_t clamp_full(int32_t v)
{
    if (v > DZ_FULL) return DZ_FULL;
    if (v < -DZ_FULL) return -DZ_FULL;
    return v;
}

#endif

#if STADIA_DZ_MODE == 2
// Plain radial dead zone, no stretch: outside the circle the raw offsets pass
// through unchanged, so the stock square envelope and slope are preserved.
static void apply_pair(uint8_t *px, uint8_t *py)
{
    int32_t ox = (int32_t)*px - STADIA_DZ_CENTRE;
    int32_t oy = (int32_t)*py - STADIA_DZ_CENTRE;

    if (ox * ox + oy * oy <= DZ_RADIUS * DZ_RADIUS) {
        *px = *py = STADIA_DZ_CENTRE;
    }
}

#elif STADIA_DZ_MODE == 1
// Radial dead zone + stretch the remaining travel back to a 127 circle.
// Direction is preserved; the square corners are rounded off.
static void apply_pair(uint8_t *px, uint8_t *py)
{
    int32_t ox = (int32_t)*px - STADIA_DZ_CENTRE;
    int32_t oy = (int32_t)*py - STADIA_DZ_CENTRE;
    uint32_t radius_sq = (uint32_t)(ox * ox) + (uint32_t)(oy * oy);

    if (radius_sq <= (uint32_t)(DZ_RADIUS * DZ_RADIUS)) {
        *px = *py = STADIA_DZ_CENTRE;
        return;
    }

    uint32_t radius = isqrt(radius_sq);
    int32_t mapped = (int32_t)(radius - (uint32_t)DZ_RADIUS) * DZ_FULL / DZ_SPAN;
    mapped = clamp_full(mapped);

    *px = (uint8_t)(STADIA_DZ_CENTRE + ox * mapped / (int32_t)radius);
    *py = (uint8_t)(STADIA_DZ_CENTRE + oy * mapped / (int32_t)radius);
}

#elif STADIA_DZ_MODE == 3
// ikun-style square-boundary stretch: rescale along the direction so the
// square envelope is kept while the dead-zone travel is restored.
static void apply_pair(uint8_t *px, uint8_t *py)
{
    int32_t ox = (int32_t)*px - STADIA_DZ_CENTRE;
    int32_t oy = (int32_t)*py - STADIA_DZ_CENTRE;
    int32_t ax = ox < 0 ? -ox : ox;
    int32_t ay = oy < 0 ? -oy : oy;
    int32_t major = ax > ay ? ax : ay;
    uint32_t radius_sq = (uint32_t)(ox * ox) + (uint32_t)(oy * oy);

    if (major == 0 || radius_sq <= (uint32_t)(DZ_RADIUS * DZ_RADIUS)) {
        *px = *py = STADIA_DZ_CENTRE;
        return;
    }

    uint32_t radius = isqrt(radius_sq);
    int32_t max_radius = (int32_t)radius * DZ_FULL / major;
    int32_t num = (int32_t)(radius - (uint32_t)DZ_RADIUS) * max_radius;
    int32_t den = (int32_t)radius * (max_radius - DZ_RADIUS);

    int32_t sx = den > 0 ? ox * num / den : ox;
    int32_t sy = den > 0 ? oy * num / den : oy;
    *px = (uint8_t)(STADIA_DZ_CENTRE + clamp_full(sx));
    *py = (uint8_t)(STADIA_DZ_CENTRE + clamp_full(sy));
}

#else
#error "Unknown STADIA_DZ_MODE"
#endif

void stadia_dz_apply(uint8_t *hid, size_t size)
{
    if (!hid || size < 8 || hid[0] != 3) return;
    apply_pair(&hid[STADIA_DZ_LEFT_X], &hid[STADIA_DZ_LEFT_Y]);
    apply_pair(&hid[STADIA_DZ_RIGHT_X], &hid[STADIA_DZ_RIGHT_Y]);
}

#endif
