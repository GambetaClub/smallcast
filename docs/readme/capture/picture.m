#import <AppKit/AppKit.h>

static NSString *text(const uint8_t *bytes, size_t length) { return [[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding]; }

// hidden.dylib answers on its own queue, so nothing can draw before the picture is taken.
int32_t rd_picture(const uint8_t *bytes, size_t length) {
    @autoreleasepool {
        NSWindow *panel = nil;
        for (NSWindow *window in NSApp.windows)
            if ([window isKindOfClass:NSPanel.class] && window.level == NSScreenSaverWindowLevel) panel = window;
        CFMessagePortRef hidden = CFMessagePortCreateRemote(NULL, (__bridge CFStringRef)[NSString stringWithFormat:@"hidden.%d", getpid()]);
        if (!panel || !hidden) return 0;
        CFDataRef reply = NULL;
        NSData *path = [text(bytes, length) dataUsingEncoding:NSUTF8StringEncoding];
        SInt32 sent = CFMessagePortSendRequest(hidden, (SInt32)panel.windowNumber, (__bridge CFDataRef)path, 5, 5, kCFRunLoopDefaultMode, &reply);
        CFRelease(hidden);
        BOOL saved = sent == kCFMessagePortSuccess && reply && CFDataGetLength(reply) > 0;
        if (reply) CFRelease(reply);
        return saved;
    }
}
