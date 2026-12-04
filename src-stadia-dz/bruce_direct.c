#include "stadia_rate.h"
#include "stadia_dz.h"
#include "config_tables.h"
#include <stdatomic.h>

enum {
    USB_GAMEPAD_ENDPOINT = 3,
    USB_CONFIGURATION_DESCRIPTOR = 0x0c,
    USB_SPEED_STATUS = 2,
    USB_HIGH_SPEED = 2,
    USB_BUSY = 2,
    USB_INVALID_REQUEST = 1,
    USB_INVALID_HANDLE = 3,
    USB_GAMEPAD_HID_SIZE = 32,
    USB_DEVICE_ROLE = 2,
    USB_CONFIG_MAX = 287,        // largest stock config descriptor (287 B audio table)
    USB_CONFIG_HID_MIN = 80,     // tables at least this long carry the HID endpoints
    USB_IN_INTERVAL = 72,        // EP 0x83 bInterval, identical offset on 80/204/287 B tables
    USB_OUT_INTERVAL = 79,       // EP 0x03 bInterval, identical offset on 80/204/287 B tables
    BLE_PACKET_SIZE = 32,
    SELECTOR_FLAG_BASE = 0x200064c0,
    SELECTOR_FLAG_A = 0x4344,
    SELECTOR_FLAG_B = 0x4345,
    RATE_FEEDBACK_MS = 90,
};

typedef struct {
    const uint8_t *data;
    uint32_t size;
} ByteSpan;

// Stock ble_send takes a report object whose first word points at a getter
// table; the first getter returns the packet bytes plus their length.
typedef const uint8_t *(*ReportGetter)(const void *object, uint32_t *length);

// Wrapper report handed to the stock ble_send so it transmits our rewritten
// copy instead of the original input report.
typedef struct {
    const void *methods;
    uint32_t length;
    uint8_t bytes[BLE_PACKET_SIZE];
} BlePacket;

typedef struct {
    _Alignas(32) uint8_t hid[USB_GAMEPAD_HID_SIZE];
    BlePacket ble;
    StadiaRateMode mode;
    uint8_t usb_config[USB_CONFIG_MAX];
} ReportBuffers;

extern _Atomic(ReportBuffers *) report_buffers;

static uint8_t *const input_task = (uint8_t *)0x200108a8;
static uint8_t *const usb_role = (uint8_t *)0x2000a2a8;
static const char rate_key[] = "XusbRate";
// Single 90 ms pulse on both motors when the rate changes.
static const uint8_t rate_feedback[STADIA_RATE_COUNT] = {96, 176, 255};

static void *(*const allocate)(size_t) = (void *(*)(size_t))0x00007f59;
static void (*const release)(void *) = (void (*)(void *))0x000080d9;
static void (*const copy_bytes)(void *, const void *, size_t) =
    (void (*)(void *, const void *, size_t))0x0000b573;
static uint32_t (*const init_usb)(uint32_t, void *, void **) =
    (uint32_t (*)(uint32_t, void *, void **))0x600550e5;
static void (*const stop_usb)(void *) = (void (*)(void *))0x600d1067;
static void (*const start_usb)(void *) = (void (*)(void *))0x600d105f;
static uint32_t (*const set_poll_period)(void *, uint32_t) =
    (uint32_t (*)(void *, uint32_t))0x60076439;
static void (*const delay_ticks)(uint32_t) = (void (*)(uint32_t))0x0000737d;
static void **(*const get_stores)(void) = (void **(*)(void))0x60065d81;
static uint32_t (*const read_setting)(void *, const char *, void *, uint32_t, uint32_t) =
    (uint32_t (*)(void *, const char *, void *, uint32_t, uint32_t))0x600cb599;
static uint32_t (*const write_setting)(void *, const char *, const void *, uint32_t) =
    (uint32_t (*)(void *, const char *, const void *, uint32_t))0x60101199;
static uint32_t (*const usb_send)(void *, uint32_t, const uint8_t *, uint32_t) =
    (uint32_t (*)(void *, uint32_t, const uint8_t *, uint32_t))0x600d0e17;
static uint32_t (*const usb_device_event)(void *, uint32_t, void *) =
    (uint32_t (*)(void *, uint32_t, void *))0x60060d55;
static uint32_t (*const usb_status)(void *, uint32_t, uint8_t *) =
    (uint32_t (*)(void *, uint32_t, uint8_t *))0x600d1179;
static void (*const rumble_payload)(const uint8_t *, uint32_t) =
    (void (*)(const uint8_t *, uint32_t))0x60058aa9;
static uint32_t (*const stock_ble_send)(void *, const void *) =
    (uint32_t (*)(void *, const void *))0x60081551;

static ReportBuffers *input_buffers(void)
{
    ReportBuffers *buffers = atomic_load(&report_buffers);
    if (buffers) return buffers;

    void *raw = allocate(sizeof *buffers + 31);
    if (!raw) return NULL;
    buffers = (ReportBuffers *)(((uintptr_t)raw + 31) & ~(uintptr_t)31);
    buffers->mode.rate_index = 0;
    buffers->mode.rate_chord = false;
    buffers->mode.suppress_guide = false;

    ReportBuffers *existing = NULL;
    if (atomic_compare_exchange_strong(&report_buffers, &existing, buffers)) return buffers;
    release(raw);
    return existing;
}

uint32_t bruce_direct_usb_init(uint32_t controller, void *config, void **handle)
{
    ReportBuffers *buffers = input_buffers();
    if (!buffers) return USB_BUSY;

    uint8_t saved_rate;
    void *store = get_stores()[0];
    if (store && read_setting(store, rate_key, &saved_rate, sizeof saved_rate, 0) == 0 &&
        saved_rate < STADIA_RATE_COUNT) {
        buffers->mode.rate_index = saved_rate;
    }
    return init_usb(controller, config, handle);
}

static uint32_t apply_usb_period(void *task, uint8_t rate)
{
    uint32_t period = stadia_report_rates[rate].period_ms;
    uint32_t status = set_poll_period(task, period);
    if (status == 0) *(uint32_t *)((uint8_t *)task + 0x6c) = period - 1;
    return status;
}

uint32_t bruce_direct_poll_period(uint8_t *task, uint32_t period)
{
    // Only the wired USB device task may take the patched rate ladder. BLE and
    // any other task go straight through the stock handler so the original
    // ~125 Hz cadence is preserved untouched.
    if (*(volatile uint32_t *)(usb_role + 0x90) != USB_DEVICE_ROLE)
        return set_poll_period(task, period);

    const uint8_t *target = *(const uint8_t **)(task + 0x240);
    ReportBuffers *buffers = atomic_load(&report_buffers);
    if (buffers && target == (const uint8_t *)0x20003064 && *(const uint32_t *)(target + 8) == 0) {
        return apply_usb_period(task, buffers->mode.rate_index);
    }
    return set_poll_period(task, period);
}

static void *active_usb_handle(void)
{
    if (*(volatile uint32_t *)(usb_role + 0x90) != USB_DEVICE_ROLE) return NULL;
    return *(void *volatile *)(usb_role + 0x98);
}

static bool change_usb_rate(ReportBuffers *buffers, uint8_t rate)
{
    void *controller = active_usb_handle();
    void *store = get_stores()[0];
    if (!controller || !store || apply_usb_period(input_task, rate) != 0) return false;
    if (write_setting(store, rate_key, &rate, sizeof rate) != 0) {
        apply_usb_period(input_task, buffers->mode.rate_index);
        return false;
    }

    bool connected = active_usb_handle() == controller;
    if (connected) stop_usb(controller);
    buffers->mode.rate_index = rate;
    if (!connected) return true;
    // Windows reads the new interrupt interval after reconnecting.
    uint32_t rumble = rate_feedback[rate] * 0x01010101u;
    rumble_payload((const uint8_t *)&rumble, sizeof rumble);
    delay_ticks(RATE_FEEDBACK_MS);
    rumble = 0;
    rumble_payload((const uint8_t *)&rumble, sizeof rumble);
    if (active_usb_handle() == controller) start_usb(controller);
    return true;
}

// Mirror the stock selector (0x600619bc) flag combination over the same RAM
// flags: A==0 -> 80 B; A!=0, B==0 -> 204 B; A!=0, B!=0 -> 287 B. The 40 B
// vendor-only table (no HID endpoint) is not covered; that mode is not expected
// during normal gamepad use.
static void pick_stock_table(const uint8_t **ptr, uint32_t *size)
{
    const uint8_t *flags = (const uint8_t *)SELECTOR_FLAG_BASE;
    uint8_t fa = flags[SELECTOR_FLAG_A];
    uint8_t fb = flags[SELECTOR_FLAG_B];
    if (fa == 0) {
        *ptr = stock_config_80;  *size = sizeof stock_config_80;
    } else if (fb == 0) {
        *ptr = stock_config_204; *size = sizeof stock_config_204;
    } else {
        *ptr = stock_config_287; *size = sizeof stock_config_287;
    }
}

uint32_t bruce_direct_usb_event(void *handle, uint32_t event, void *param)
{
    if (event != USB_CONFIGURATION_DESCRIPTOR) {
        // Device identity, HID report map, BOS, vendor and everything else stay
        // routed through the stock handler so the Stadia identity is intact.
        return usb_device_event(handle, event, param);
    }

    ReportBuffers *buffers = atomic_load(&report_buffers);
    if (!param || !buffers) return USB_INVALID_REQUEST;

    const uint8_t *stock;
    uint32_t size;
    pick_stock_table(&stock, &size);
    if (size == 0 || size > USB_CONFIG_MAX) return USB_INVALID_REQUEST;

    uint8_t speed = 0;
    uint32_t speed_status = usb_status(handle, USB_SPEED_STATUS, &speed);
    const StadiaReportRate *rate = &stadia_report_rates[buffers->mode.rate_index];

    copy_bytes(buffers->usb_config, stock, size);
    if (size >= USB_CONFIG_HID_MIN && speed_status == 0) {
        buffers->usb_config[USB_IN_INTERVAL] = speed == USB_HIGH_SPEED
            ? rate->high_speed_interval : rate->full_speed_interval;
        buffers->usb_config[USB_OUT_INTERVAL] = speed == USB_HIGH_SPEED ? 6 : 4;
    }
    *(ByteSpan *)param = (ByteSpan){buffers->usb_config, size};
    return 0;
}

uint32_t bruce_direct_usb_send(void *handle, uint32_t endpoint, const uint8_t *data, uint32_t size)
{
    if (endpoint != USB_GAMEPAD_ENDPOINT) return usb_send(handle, endpoint, data, size);
    if (!handle) return USB_INVALID_HANDLE;
    if (!data || size < STADIA_HID_INPUT_MIN_SIZE || data[0] != 3) return USB_BUSY;
    ReportBuffers *buffers = atomic_load(&report_buffers);
    if (!buffers) return USB_BUSY;

    size_t copy = size > USB_GAMEPAD_HID_SIZE ? USB_GAMEPAD_HID_SIZE : size;
    copy_bytes(buffers->hid, data, copy);

    // Dead zone first, so the hotkey logic below still sees real button bits.
    stadia_dz_apply(buffers->hid, copy);

    StadiaRateAction action = stadia_rate_step(&buffers->mode, buffers->hid, copy);
    uint8_t rate = buffers->mode.rate_index;
    if (action == STADIA_RATE_UP && change_usb_rate(buffers, rate + 1)) return USB_BUSY;
    if (action == STADIA_RATE_DOWN && change_usb_rate(buffers, rate - 1)) return USB_BUSY;

    if (((const volatile uint8_t *)handle)[0x11]) return USB_BUSY;
    return usb_send(handle, endpoint, buffers->hid, copy);
}

static const uint8_t *ble_packet_bytes(const void *object, uint32_t *length)
{
    const BlePacket *packet = (const BlePacket *)object;
    *length = packet->length;
    return packet->bytes;
}

static const ReportGetter ble_packet_methods[] = {ble_packet_bytes};

// The BLE path hands the stock sender a report object, not a byte buffer, so we
// wrap a rewritten copy in our own getter and let the stock routine do the
// characteristic write exactly as it always has.
uint32_t bruce_direct_ble_send(void *context, const void *report)
{
    if (!report) return stock_ble_send(context, report);

    uint32_t size = 0;
    const ReportGetter *methods = *(const ReportGetter *const *)report;
    const uint8_t *hid = methods[0](report, &size);
    if (!hid || size < STADIA_HID_INPUT_MIN_SIZE || hid[0] != 3)
        return stock_ble_send(context, report);

    ReportBuffers *buffers = input_buffers();
    if (!buffers) return stock_ble_send(context, report);

    BlePacket *packet = &buffers->ble;
    packet->methods = ble_packet_methods;
    // The stock sender copies (size - 1) bytes and drops the report id, so the
    // length has to match the original report exactly.
    packet->length = size;
    size_t copy = size > BLE_PACKET_SIZE ? BLE_PACKET_SIZE : size;
    copy_bytes(packet->bytes, hid, copy);
    stadia_dz_apply(packet->bytes, copy);
    return stock_ble_send(context, packet);
}
