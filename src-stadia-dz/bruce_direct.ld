ENTRY(bruce_direct_usb_send)

SECTIONS {
    .payload 0x6013d5a8 : {
        LONG(bruce_direct_usb_send)
        LONG(0x60058B65 | 1)   // usb_receive: stock passthrough (not redirected)
        LONG(bruce_direct_usb_event)
        LONG(bruce_direct_ble_send)
        LONG(0x600DF4C1 | 1)   // ble_receive: stock
        LONG(0x600DF4C5 | 1)   // ble_report_map: stock
        LONG(bruce_direct_usb_init)
        LONG(bruce_direct_poll_period)
        KEEP(*(.text.bruce_direct_*))
        *(.text .text.*)
        *(.rodata .rodata.*)
    }

    /* Alignment word immediately above the original zeroed globals. */
    report_buffers = 0x2002a824;
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) }
}

ASSERT(SIZEOF(.payload) <= 0x840, "Rate payload exceeds the zero initializer region")
