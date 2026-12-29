#import "native.h"
#import <Carbon/Carbon.h>
#import <IOKit/hidsystem/IOLLEvent.h>

enum { PASTED, NOT_ALLOWED, NO_KEY };

static const int64_t FOCUS_RETURNS = 120 * NSEC_PER_MSEC;

int32_t sc_key_for_v(TISInputSourceRef keyboard) {
    CFDataRef layout = TISGetInputSourceProperty(keyboard, kTISPropertyUnicodeKeyLayoutData);
    if (!layout) return -1;
    for (UInt16 key = 0; key < 128; key++) {
        UInt32 dead = 0;
        UniChar typed[4];
        UniCharCount count = 0;
        // With Command down, as "Dvorak - QWERTY ⌘" and the layouts without Latin letters change then.
        UCKeyTranslate((const UCKeyboardLayout *)CFDataGetBytePtr(layout), key, kUCKeyActionDown, cmdKey >> 8, LMGetKbdType(), kUCKeyTranslateNoDeadKeysMask, &dead, 4, &count, typed);
        if (count == 1 && typed[0] == 'v') return key;
    }
    return -1;
}

CGEventRef sc_command_key(int32_t key, bool down) {
    CGEventSourceRef source = CGEventSourceCreate(kCGEventSourceStatePrivate);
    CGEventRef event = CGEventCreateKeyboardEvent(source, (CGKeyCode)key, down);
    CGEventSetFlags(event, kCGEventFlagMaskCommand | NX_DEVICELCMDKEYMASK);
    CFRelease(source);
    return event;
}

int32_t sc_can_paste(void) { return CGPreflightPostEventAccess(); }

void sc_ask_to_paste(void) { CGRequestPostEventAccess(); }

int32_t sc_paste(void) {
    if (!sc_can_paste()) return NOT_ALLOWED;
    TISInputSourceRef keyboard = TISCopyCurrentKeyboardLayoutInputSource();
    int32_t key = sc_key_for_v(keyboard);
    CFRelease(keyboard);
    if (key < 0) return NO_KEY;
    // On the queue of the copies, so the text is on the pasteboard before the keys arrive.
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, FOCUS_RETURNS), sc_pasteboard_queue(), ^{
        for (int down = 1; down >= 0; down--) {
            CGEventRef event = sc_command_key(key, down);
            CGEventPost(kCGSessionEventTap, event);
            CFRelease(event);
        }
    });
    return PASTED;
}
