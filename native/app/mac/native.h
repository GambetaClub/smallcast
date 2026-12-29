#import <AppKit/AppKit.h>

extern void *blood_mac_nswindow(uint64_t host);
extern uint64_t blood_ui_post_event(uint64_t host, uint64_t kind, uint64_t mods, int64_t a, int64_t b);

dispatch_queue_t sc_pasteboard_queue(void);

enum { COPIES, READS, CHOICES, UPDATES };

// A text for the app to take when it gets the event.
void sc_deliver(uint32_t to, NSData *text, uint64_t host, uint64_t event, int64_t a, int64_t b);

static inline NSString *sc_string(const uint8_t *bytes, size_t length) {
    return [[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding];
}
