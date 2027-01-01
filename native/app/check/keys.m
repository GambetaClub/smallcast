#import <AppKit/AppKit.h>
#import <Carbon/Carbon.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#import <mach/mach.h>

static NSWindow *panel(void) {
    for (NSWindow *window in NSApp.windows)
        if ([window isKindOfClass:NSPanel.class] && window.level == NSScreenSaverWindowLevel) return window;
    fprintf(stderr, "check: the app has no panel at the level of the screen saver\n");
    exit(1);
}

void ck_press(uint32_t code, uint32_t flags, uint32_t character) {
    @autoreleasepool {
    unichar one = (unichar)character;
    NSString *text = [NSString stringWithCharacters:&one length:1];
    [NSApp postEvent:[NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint modifierFlags:flags timestamp:NSProcessInfo.processInfo.systemUptime
                                  windowNumber:panel().windowNumber context:nil characters:text charactersIgnoringModifiers:text isARepeat:NO keyCode:(unsigned short)code]
             atStart:NO];
    }
}

void ck_shortcut(uint32_t number) {
    // The first window of a process gets this signature (pkg/ui mac/shell_mac.m:68).
    EventHotKeyID key = { .signature = 'BlUI', .id = number };
    EventRef event = NULL;
    CreateEvent(NULL, kEventClassKeyboard, kEventHotKeyPressed, GetCurrentEventTime(), kEventAttributeNone, &event);
    SetEventParameter(event, kEventParamDirectObject, typeEventHotKeyID, sizeof key, &key);
    SendEventToEventTarget(event, GetApplicationEventTarget());
    ReleaseEvent(event);
}

void ck_lose_focus(void) {
    [NSNotificationCenter.defaultCenter postNotificationName:NSWindowDidResignKeyNotification object:panel()];
}

int32_t ck_on_screen(void) { return panel().isVisible; }

int32_t ck_has_dock_icon(void) { return NSApp.activationPolicy != NSApplicationActivationPolicyAccessory; }

void ck_compose(const uint8_t *bytes, size_t length) {
    NSString *text = [[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding];
    [(id<NSTextInputClient>)panel().firstResponder setMarkedText:text selectedRange:NSMakeRange(text.length, 0) replacementRange:NSMakeRange(NSNotFound, 0)];
}

void ck_commit(const uint8_t *bytes, size_t length) {
    NSString *text = [[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding];
    [(id<NSTextInputClient>)panel().firstResponder insertText:text replacementRange:NSMakeRange(NSNotFound, 0)];
}

uint64_t ck_memory(int32_t peak) {
    task_vm_info_data_t info;
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    task_info(mach_task_self(), TASK_VM_INFO, (task_info_t)&info, &count);
    return peak ? (uint64_t)info.ledger_phys_footprint_peak : info.phys_footprint;
}

uint64_t ck_cpu_ns(void) { return clock_gettime_nsec_np(CLOCK_PROCESS_CPUTIME_ID); }

static NSData *pictures[3];
static NSInteger row_bytes;

// The hidden library answers on its own queue, so this thread cannot draw before the picture is taken.
int32_t ck_save(const uint8_t *path, size_t length) {
    @autoreleasepool {
        CFMessagePortRef hidden = CFMessagePortCreateRemote(NULL, (__bridge CFStringRef)[NSString stringWithFormat:@"hidden.%d", getpid()]);
        if (!hidden) return 0;
        CFDataRef reply = NULL;
        SInt32 sent = CFMessagePortSendRequest(hidden, (SInt32)panel().windowNumber, (__bridge CFDataRef)[NSData dataWithBytes:path length:length], 5, 5, kCFRunLoopDefaultMode, &reply);
        CFRelease(hidden);
        BOOL saved = sent == kCFMessagePortSuccess && reply && CFDataGetLength(reply) > 0;
        if (reply) CFRelease(reply);
        return saved;
    }
}

int32_t ck_picture(uint32_t slot) {
    @autoreleasepool {
        NSString *path = [NSTemporaryDirectory() stringByAppendingFormat:@"smallcast-check.%d.png", getpid()];
        int32_t saved = ck_save((const uint8_t *)path.UTF8String, strlen(path.UTF8String));
        NSBitmapImageRep *image = [NSBitmapImageRep imageRepWithData:[NSData dataWithContentsOfFile:path]];
        [NSFileManager.defaultManager removeItemAtPath:path error:NULL];
        if (!saved || !image) return 0;
        row_bytes = image.bytesPerRow;
        pictures[slot] = [NSData dataWithBytes:image.bitmapData length:(NSUInteger)(image.bytesPerRow * image.pixelsHigh)];
        return 1;
    }
}

uint32_t ck_difference(uint32_t one, uint32_t other) {
    NSData *a = pictures[one], *b = pictures[other];
    if (a.length == 0 || a.length != b.length) return 1000000;
    const uint8_t *p = a.bytes, *q = b.bytes;
    uint64_t far = 0;
    for (NSUInteger i = 0; i < a.length; i++) far += abs(p[i] - q[i]) > 8;
    return (uint32_t)(far * 1000000 / a.length);
}

static uint64_t distance(NSImage *icon, const uint8_t *shown, NSInteger side) {
    NSBitmapImageRep *drawn = [[NSBitmapImageRep alloc] initWithBitmapDataPlanes:NULL pixelsWide:side pixelsHigh:side bitsPerSample:8 samplesPerPixel:4 hasAlpha:YES isPlanar:NO colorSpaceName:NSDeviceRGBColorSpace bytesPerRow:side * 4 bitsPerPixel:32];
    NSGraphicsContext *before = NSGraphicsContext.currentContext;
    NSGraphicsContext.currentContext = [NSGraphicsContext graphicsContextWithBitmapImageRep:drawn];
    [[NSColor colorWithSRGBRed:0x26 / 255.0 green:0x26 / 255.0 blue:0x26 / 255.0 alpha:1] set];
    NSRectFill(NSMakeRect(0, 0, side, side));
    [icon drawInRect:NSMakeRect(0, 0, side, side)];
    NSGraphicsContext.currentContext = before;
    uint64_t sum = 0;
    for (NSInteger y = 0; y < side; y++)
        for (NSInteger x = 0; x < side * 4; x++) sum += abs(drawn.bitmapData[y * side * 4 + x] - shown[y * row_bytes + x]);
    return sum;
}

int32_t ck_icon_loaded(const uint8_t *bytes, size_t length, uint32_t slot, uint32_t x, uint32_t y, uint32_t points) {
    @autoreleasepool {
        NSString *path = [[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding];
        NSInteger scale = row_bytes / 4 / (NSInteger)panel().frame.size.width;
        const uint8_t *shown = (const uint8_t *)pictures[slot].bytes + y * scale * row_bytes + x * scale * 4;
        NSInteger side = points * scale;
        uint64_t real = distance([NSWorkspace.sharedWorkspace iconForFile:path], shown, side);
        uint64_t stand_in = distance([NSWorkspace.sharedWorkspace iconForContentType:UTTypeApplicationBundle], shown, side);
        return real < stand_in;
    }
}

void ck_mouse(uint32_t type, int32_t x, int32_t y, uint32_t flags) {
    @autoreleasepool {
        NSPoint at = NSMakePoint(x, panel().contentView.bounds.size.height - y);
        [NSApp postEvent:[NSEvent mouseEventWithType:(NSEventType)type location:at modifierFlags:flags timestamp:NSProcessInfo.processInfo.systemUptime
                                        windowNumber:panel().windowNumber context:nil eventNumber:0 clickCount:1 pressure:1]
                 atStart:NO];
    }
}
