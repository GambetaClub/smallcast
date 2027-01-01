#import "native.h"
#import <QuartzCore/QuartzCore.h>

enum { LOOK_CHANGED = 0x5001, STATUS_CLICKED, MENU_PICKED };
enum { MENU_OPEN = 1, MENU_QUIT = 2, MENU_PREFERENCES = 3 };

@interface SmallcastApplication : NSApplication
@end
@implementation SmallcastApplication
// Blood's ensure_app_initialized (pkg/ui mac/shell_mac.m:2207) asks for a Dock icon.
- (BOOL)setActivationPolicy:(__unused NSApplicationActivationPolicy)wanted {
    return [super setActivationPolicy:NSApplicationActivationPolicyAccessory];
}
@end

void sc_make_app(void) {
    static id<NSObject> awake;
    [SmallcastApplication sharedApplication];
    // Started hidden (`open -j`), AppKit holds back every window until the first unhide; after a later hide, showing one is enough.
    [NSApp unhideWithoutActivation];
    awake = [NSProcessInfo.processInfo beginActivityWithOptions:NSActivityUserInitiatedAllowingIdleSystemSleep reason:@"Answer the shortcut at once"];
}

int32_t sc_is_light(void) {
    NSAppearanceName look = [NSApp.effectiveAppearance bestMatchFromAppearancesWithNames:@[ NSAppearanceNameAqua, NSAppearanceNameDarkAqua ]];
    return [look isEqualToString:NSAppearanceNameAqua];
}

size_t sc_language(uint8_t *code, size_t room) {
    @autoreleasepool {
        NSUInteger used = 0;
        NSString *language = NSBundle.mainBundle.preferredLocalizations.firstObject;
        [language getBytes:code maxLength:room usedLength:&used encoding:NSUTF8StringEncoding options:0 range:NSMakeRange(0, language.length) remainingRange:NULL];
        return used;
    }
}

@interface Watcher : NSObject
@property uint64_t host;
@property NSStatusItem *item;
@property NSMenu *menu;
@end
@implementation Watcher
- (void)observeValueForKeyPath:(__unused NSString *)path ofObject:(__unused id)object change:(__unused NSDictionary *)change context:(__unused void *)context {
    blood_ui_post_event(self.host, LOOK_CHANGED, 0, 0, 0);
}
- (void)clicked:(NSStatusBarButton *)button {
    if (NSApp.currentEvent.type != NSEventTypeRightMouseDown) {
        blood_ui_post_event(self.host, STATUS_CLICKED, 0, 0, 0);
        return;
    }
    self.item.menu = self.menu;
    [button performClick:nil];
    self.item.menu = nil;
}
- (void)picked:(NSMenuItem *)item {
    blood_ui_post_event(self.host, MENU_PICKED, 0, item.tag, 0);
}
// AppKit's own handler answers "canceled", because ui refuses to terminate and closes later: that stops a log out or a shutdown.
- (void)quit:(__unused NSAppleEventDescriptor *)event answer:(__unused NSAppleEventDescriptor *)answer {
    [self.menu cancelTracking];
    blood_ui_post_event(self.host, MENU_PICKED, 0, MENU_QUIT, 0);
}
@end

static Watcher *watcher;

void sc_prepare_panel(uint64_t host) {
    NSWindow *panel = (__bridge NSWindow *)blood_mac_nswindow(host);
    panel.animationBehavior = NSWindowAnimationBehaviorNone;
    panel.collectionBehavior |= NSWindowCollectionBehaviorIgnoresCycle;
    watcher = [Watcher new];
    watcher.host = host;
    [NSApp addObserver:watcher forKeyPath:@"effectiveAppearance" options:0 context:NULL];
    [NSAppleEventManager.sharedAppleEventManager setEventHandler:watcher andSelector:@selector(quit:answer:) forEventClass:kCoreEventClass andEventID:kAEQuitApplication];
}

static CAMetalLayer *surface(NSView *view) {
    if ([view.layer isKindOfClass:CAMetalLayer.class]) return (CAMetalLayer *)view.layer;
    for (NSView *child in view.subviews) {
        CAMetalLayer *found = surface(child);
        if (found) return found;
    }
    return nil;
}

static CAMetalLayer *panel_surface(uint64_t host) { return surface(((__bridge NSWindow *)blood_mac_nswindow(host)).contentView); }

// Only one: the panel's picture keeps a surface, so taking all three can block for a full second.
void sc_drop_spare_surfaces(uint64_t host) {
    @autoreleasepool {
        CAMetalLayer *layer = panel_surface(host);
        layer.drawableSize = CGSizeMake(1, 1);
        [layer nextDrawable];
    }
}

void sc_restore_surfaces(uint64_t host) {
    @autoreleasepool {
        CAMetalLayer *layer = panel_surface(host);
        CGFloat scale = layer.contentsScale;
        layer.drawableSize = CGSizeMake(round(layer.bounds.size.width * scale), round(layer.bounds.size.height * scale));
        [layer nextDrawable];
    }
}

static NSMenuItem *entry(NSString *title, SEL action, NSString *key, NSInteger tag) {
    NSMenuItem *item = [[NSMenuItem alloc] initWithTitle:title action:action keyEquivalent:key];
    item.target = watcher;
    item.tag = tag;
    return item;
}

void sc_name_menu(const uint8_t *open, size_t open_length, const uint8_t *preferences, size_t preferences_length, const uint8_t *quit, size_t quit_length) {
    @autoreleasepool {
        watcher.menu = [NSMenu new];
        [watcher.menu addItem:entry(sc_string(open, open_length), @selector(picked:), @"", MENU_OPEN)];
        [watcher.menu addItem:entry(sc_string(preferences, preferences_length), @selector(picked:), @",", MENU_PREFERENCES)];
        [watcher.menu addItem:NSMenuItem.separatorItem];
        [watcher.menu addItem:entry(sc_string(quit, quit_length), @selector(picked:), @"q", MENU_QUIT)];
    }
}

void sc_add_status_item(void) {
    watcher.item = [NSStatusBar.systemStatusBar statusItemWithLength:NSSquareStatusItemLength];
    NSStatusBarButton *button = watcher.item.button;
    NSImage *image = [NSBundle.mainBundle imageForResource:@"tray"];
    image.size = NSMakeSize(18, 18);
    image.template = YES;
    button.image = image;
    button.accessibilityLabel = @"smallcast";
    button.target = watcher;
    button.action = @selector(clicked:);
    [button sendActionOn:NSEventMaskLeftMouseDown | NSEventMaskRightMouseDown];
}

// The shell sends its views only the left button.
void sc_watch_right_clicks(uint64_t host, uint64_t event) {
    [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskRightMouseDown handler:^(NSEvent *press) {
        NSWindow *panel = (__bridge NSWindow *)blood_mac_nswindow(host);
        if (press.window != panel) return press;
        NSPoint at = press.locationInWindow;
        blood_ui_post_event(host, event, 0, lround(at.x * 16), lround((panel.contentView.bounds.size.height - at.y) * 16));
        return (NSEvent *)nil;
    }];
}
