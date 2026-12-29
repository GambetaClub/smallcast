#import <AppKit/AppKit.h>
#import <ImageIO/ImageIO.h>
#import <crt_externs.h>
#import <dlfcn.h>
#import <libproc.h>
#import <notify.h>
#import <objc/runtime.h>
#import <pwd.h>
#import <spawn.h>

static const CGFloat FAR = 5000;
// A swipe between Spaces flies every other window across the display, however far away it is. Mission Control moves these too.
static const NSWindowCollectionBehavior PINNED =
    NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorStationary | NSWindowCollectionBehaviorIgnoresCycle;

extern int CGSMainConnectionID(void);
extern int CGSSetWindowAlpha(int connection, CGWindowID window, float alpha);
extern int CGSGetWindowAlpha(int connection, CGWindowID window, float *alpha);
// The SDK hides CGWindowListCreateImage; screencapture refuses windows outside every display.
extern CGImageRef capture(CGRect, uint32_t, CGWindowID, uint32_t) __asm("_CGWindowListCreateImage");

static BOOL shown(void) { return getenv("CHECK_SHOWN") != NULL; }

static NSRect moved(NSRect frame) {
    if (shown()) return frame;
    NSRect displays = NSZeroRect;
    for (NSScreen *screen in NSScreen.screens) displays = NSUnionRect(displays, screen.frame);
    frame.origin.x = MAX(frame.origin.x, NSMaxX(displays) + FAR);
    frame.origin.y = MIN(frame.origin.y, NSMinY(displays) - FAR - NSHeight(frame));
    return frame;
}

static void (*init_frame)(id, SEL, NSRect, NSUInteger, NSUInteger, BOOL);
static void (*set_frame)(id, SEL, NSRect);
static void (*set_from_server)(id, SEL, NSRect, BOOL, BOOL);
static void (*set_stashing)(id, SEL, NSRect, BOOL, BOOL);
static void (*place)(id, SEL, NSRect, BOOL);
static void (*server_frame)(id, SEL, NSRect);
static void (*server_move)(id, SEL, NSPoint, NSSize, BOOL);
static BOOL (*set_policy)(id, SEL, NSApplicationActivationPolicy);
static void (*order)(id, SEL, id);
static void (*set_behavior)(id, SEL, NSWindowCollectionBehavior);
static void (*set_alpha)(id, SEL, CGFloat);
static void (*set_opacity)(id, SEL, CGFloat);
static void (*set_style)(id, SEL, NSUInteger);
static NSUInteger (*style_of)(id, SEL);
static NSEvent *(*next_event)(id, SEL, NSEventMask, NSDate *, NSRunLoopMode, BOOL);
static int pictured;
static NSScreen *(*screen_of)(id, SEL);
static struct { Class class; Method method; IMP ours; } guards[80];
static int guarded;

static void give_up(const char *why, SEL name) {
    fprintf(stderr, "hidden: %s %s, refusing to go on\n", why, sel_getName(name));
    _exit(70);
}

// Neither macOS nor the app itself: another library that was loaded into it.
static BOOL foreign(const void *code) {
    Dl_info from;
    return !dladdr(code, &from) || (from.dli_fbase != _NSGetMachExecuteHeader() && strncmp(from.dli_fname, "/System/", 8));
}

__attribute__((destructor)) static void check_guards(void) {
    for (int i = 0; i < guarded; i++)
        if (method_getImplementation(guards[i].method) != guards[i].ours) give_up("something replaced the guard on", method_getName(guards[i].method));
}

// A method added to a subclass hides the guard without replacing it.
static void check_object(id object) {
    for (int i = 0; i < guarded; i++) {
        SEL name = method_getName(guards[i].method);
        if (![object isKindOfClass:guards[i].class]) continue;
        IMP now = class_getMethodImplementation(object_getClass(object), name);
        if (now != guards[i].ours && foreign(now)) give_up("a library covered the guard on", name);
    }
}

static NSEvent *hidden_next_event(NSApplication *self, SEL name, NSEventMask mask, NSDate *until, NSRunLoopMode mode, BOOL dequeue) {
    check_guards();
    check_object(self);
    for (NSWindow *window in self.windows) check_object(window);
    return next_event(self, name, mask, until, mode, dequeue);
}

static void log_frame(NSRect frame) {
    static int wanted = -1;
    if (wanted < 0) wanted = getenv("HIDDEN_FRAMES") != NULL;
    if (!wanted || NSEqualRects(frame, moved(frame))) return;
    NSRect screen = NSScreen.screens.firstObject.frame;
    fprintf(stderr, "hidden: frame %g %g center %g %g corner %g %g\n", frame.size.width, frame.size.height, NSMidX(frame) - NSMidX(screen),
            NSMidY(frame) - NSMidY(screen), NSMaxX(screen) - frame.origin.x, NSMaxY(frame) - NSMinY(screen));
}

static void hidden_init(id self, SEL name, NSRect frame, NSUInteger style, NSUInteger backing, BOOL defer) {
    log_frame(frame);
    init_frame(self, name, moved(frame), style & ~NSWindowStyleMaskFullScreen, backing, defer);
}
static void hidden_set(id self, SEL name, NSRect frame) {
    log_frame(frame);
    set_frame(self, name, moved(frame));
}
static void hidden_from_server(id self, SEL name, NSRect frame, BOOL display, BOOL server) {
    log_frame(frame);
    set_from_server(self, name, moved(frame), display, server);
}
static void hidden_stashing(id self, SEL name, NSRect frame, BOOL display, BOOL stash) {
    log_frame(frame);
    set_stashing(self, name, moved(frame), display, stash);
}
// AppKit clamps a full screen window onto its display after the setters above, and only then calls this.
static void hidden_place(id self, SEL name, NSRect frame, BOOL server) {
    check_guards();
    place(self, name, moved(frame), server && NSEqualRects(frame, moved(frame)));
}
static void hidden_server_frame(id self, SEL name, NSRect frame) { server_frame(self, name, moved(frame)); }
static void hidden_server_move(NSObject *self, SEL name, NSPoint to, NSSize delta, BOOL child) {
    NSSize size = [[self valueForKey:@"size"] sizeValue];
    NSPoint far = moved((NSRect){ to, size }).origin;
    server_move(self, name, far, NSMakeSize(delta.width + far.x - to.x, delta.height + far.y - to.y), child);
}
static void pinned(id self, SEL name, NSWindowCollectionBehavior wanted) { set_behavior(self, name, PINNED); }
static void hidden_style(id self, SEL name, NSUInteger wanted) {
    if (foreign(__builtin_return_address(0))) give_up("a library called", name);
    set_style(self, name, wanted & ~NSWindowStyleMaskFullScreen);
}
static NSUInteger windowed_style(id self, SEL name) { return style_of(self, name) & ~NSWindowStyleMaskFullScreen; }
static void transparent(id self, SEL name, CGFloat wanted) { set_opacity(self, name, shown() ? wanted : 0); }
static NSWindowAnimationBehavior still(id self, SEL name) { return NSWindowAnimationBehaviorNone; }
static void hidden_order(NSWindow *self, SEL name, id options) {
    check_guards();
    check_object(self);
    self.ignoresMouseEvents = YES;
    self.collectionBehavior = PINNED;
    set_alpha(self, @selector(setAlphaValue:), shown() ? 1 : 0);
    if (!NSEqualRects(self.frame, moved(self.frame))) [self setFrame:moved(self.frame) display:NO];
    order(self, name, options);
}
static void front_without_key(NSWindow *self, SEL name, id sender) { [self orderFrontRegardless]; }
static NSRect keep_frame(id self, SEL name, NSRect frame, NSScreen *screen) { return frame; }
static NSScreen *some_screen(id self, SEL name) { return screen_of(self, name) ?: NSScreen.screens.firstObject; }
static NSWindowOcclusionState visible(id self, SEL name) { return NSWindowOcclusionStateVisible; }
static void unanimated(NSWindow *self, SEL name, NSRect frame, BOOL display, BOOL animate) { [self setFrame:frame display:display]; }
static void nothing(void) {}
// Silent, and as macOS does, no new start while the same sound still lasts.
static BOOL sounding(NSSound *sound, SEL name) {
    static char until;
    NSTimeInterval now = NSProcessInfo.processInfo.systemUptime;
    if (now < [objc_getAssociatedObject(sound, &until) doubleValue]) return NO;
    objc_setAssociatedObject(sound, &until, @(now + sound.duration), OBJC_ASSOCIATION_RETAIN_NONATOMIC);
    return YES;
}
// Accessory drops the Dock icon; every other policy could put one there.
static BOOL without_dock_icon(id self, SEL name, NSApplicationActivationPolicy wanted) {
    return wanted == NSApplicationActivationPolicyAccessory ? set_policy(self, name, wanted) : YES;
}
static BOOL never(void) { return NO; }
static NSModalResponse no_file(void) { return NSModalResponseCancel; }

static BOOL blank(CGImageRef image) {
    if (!image) return YES;
    UInt8 middle = 0;
    CGContextRef pixel = CGBitmapContextCreate(&middle, 1, 1, 8, 1, NULL, (CGBitmapInfo)kCGImageAlphaOnly);
    CGFloat width = CGImageGetWidth(image), height = CGImageGetHeight(image);
    CGContextDrawImage(pixel, CGRectMake(-floor(width / 2), -floor(height / 2), width, height), image);
    CGContextRelease(pixel);
    return middle == 0;
}

// A transparent window gives an empty picture. Done here, off the main thread, so it ends even if whoever asked is gone.
static CFDataRef picture(CFMessagePortRef port, SInt32 window, CFDataRef path, void *info) {
    int connection = CGSMainConnectionID();
    double began = NSProcessInfo.processInfo.systemUptime;
    notify_set_state(pictured, UINT64_MAX);
    CGSSetWindowAlpha(connection, window, 1);
    CGImageRef image = NULL;
    // The window server says 1 before it draws it, so only the picture tells.
    while (blank(image) && NSProcessInfo.processInfo.systemUptime - began < 0.5) {
        CGImageRelease(image);
        image = capture(CGRectNull, kCGWindowListOptionIncludingWindow, window, kCGWindowImageBoundsIgnoreFraming);
    }
    CGSSetWindowAlpha(connection, window, shown() ? 1 : 0);
    float applied;
    CGSGetWindowAlpha(connection, window, &applied);  // returns once hidden-proof can see the 0
    notify_set_state(pictured, clock_gettime_nsec_np(CLOCK_UPTIME_RAW));
    double ms = (NSProcessInfo.processInfo.systemUptime - began) * 1000;
    if (blank(image)) {
        CGImageRelease(image);
        return NULL;
    }
    NSURL *file = [NSURL fileURLWithPath:[[NSString alloc] initWithData:(__bridge NSData *)path encoding:NSUTF8StringEncoding]];
    CGImageDestinationRef png = CGImageDestinationCreateWithURL((__bridge CFURLRef)file, CFSTR("public.png"), 1, NULL);
    if (png) CGImageDestinationAddImage(png, image, NULL);
    BOOL saved = png && CGImageDestinationFinalize(png);
    if (png) CFRelease(png);
    CGImageRelease(image);
    return saved ? CFDataCreate(NULL, (UInt8 *)&ms, sizeof ms) : NULL;
}

static IMP replace(NSString *class, NSString *name, IMP with) {
    Method method = class_getInstanceMethod(NSClassFromString(class), NSSelectorFromString(name));
    if (!method) {
        fprintf(stderr, "hidden: this macOS has no -[%s %s], refusing to show a window\n", class.UTF8String, name.UTF8String);
        _exit(70);
    }
    if (guarded == sizeof guards / sizeof *guards) give_up("no room for the guard on", method_getName(method));
    guards[guarded].class = NSClassFromString(class);
    guards[guarded].method = method;
    guards[guarded++].ours = with;
    return method_setImplementation(method, with);
}

static void refuse(NSString *class, NSString *name) {
    replace(class, name, imp_implementationWithBlock(^BOOL(id self) {
        fprintf(stderr, "hidden: asked %s\n", name.UTF8String);
        return YES;
    }));
}

extern int sandbox_init(const char *profile, uint64_t flags, char **error);
#ifndef ALSO_REFUSED
#define ALSO_REFUSED ""
#endif

// The kernel refuses, for the app and for every program that it starts. A stand-in for the start of a program still comes first.
static void open_nothing(void) {
    NSString *rules = [NSString stringWithFormat:@"(version 1)(allow default)(deny lsopen appleevent-send)(deny process-exec " ALSO_REFUSED
        "(literal \"/usr/bin/open\") (literal \"/usr/bin/osascript\") (literal \"/bin/launchctl\") (subpath \"%s/Applications\")"
        "(subpath \"/Applications\") (subpath \"/System/Applications\") (subpath \"/System/Library/CoreServices\")"
        "(subpath \"/System/Cryptexes\") (subpath \"/System/Volumes/Preboot/Cryptexes\"))"
        // /usr/bin/git and python3 live in there. A Mac with several Xcodes has names such as Xcode_26.6.app.
        "(allow process-exec (regex #\"^/Applications/Xcode[^/]*[.]app/Contents/Developer/\"))"
        "(deny process-exec (regex #\"^/Applications/Xcode[^/]*[.]app/Contents/Developer/Applications/\"))"
        // macOS starts no setuid program inside a sandbox.
        "(allow process-exec (literal \"/bin/ps\") (literal \"/usr/bin/top\") (with no-sandbox))", getpwuid(getuid())->pw_dir];
    char *error = NULL;
    if (!sandbox_init(rules.UTF8String, 0, &error)) return;
    fprintf(stderr, "hidden: cannot keep the app from opening others: %s\n", error);
    _exit(70);
}

static pid_t app;
static int proof = -1;

// hidden-proof reads this file at its end. A file, because a forked child can still write to it.
static void find_proof(void) {
    app = getpid();
    struct proc_bsdshortinfo info;
    for (pid_t pid = getppid(); pid > 1 && proc_pidinfo(pid, PROC_PIDT_SHORTBSDINFO, 0, &info, sizeof info) == sizeof info; pid = info.pbsi_ppid) {
        if (strcmp(info.pbsi_comm, "hidden-proof")) continue;
        char path[PATH_MAX];
        confstr(_CS_DARWIN_USER_TEMP_DIR, path, sizeof path);
        proof = open([NSString stringWithFormat:@"%s/hidden-proof.%d", path, pid].UTF8String, O_WRONLY | O_APPEND | O_CLOEXEC);
        return;
    }
}

static int tell(int error, const char *path) {
    if (error != EPERM) return error;
    dprintf(STDERR_FILENO, "hidden: pid %d was refused to start %s\n", app, path);
    if (proof >= 0) dprintf(proof, "pid %d was refused to start %s\n", app, path);
    return error;
}
static int spawned(pid_t *pid, const char *path, const posix_spawn_file_actions_t *files, const posix_spawnattr_t *how, char *const words[], char *const env[]) {
    return tell(posix_spawn(pid, path, files, how, words, env), path);
}
static int executed(const char *path, char *const words[], char *const env[]) {
    execve(path, words, env);
    errno = tell(errno, path);
    return -1;
}
// NSTask asks this first, and would give up without a try that can be told.
static int accessed(const char *path, int mode) {
    int answer = access(path, mode);
    return answer && errno == EPERM && mode & X_OK ? access(path, mode & ~X_OK) : answer;
}
__attribute__((used, section("__DATA,__interpose"))) static struct { const void *with, *real; } starts[] = {
    { spawned, posix_spawn }, { executed, execve }, { accessed, access },
};

// Every check sees a dark Mac, whatever this one is set to; a look that the app chose itself stays.
static NSAppearance *dark_mac(NSApplication *app, SEL key) { return app.appearance ?: [NSAppearance appearanceNamed:NSAppearanceNameDarkAqua]; }

__attribute__((constructor)) static void hide(void) {
    unsetenv("DYLD_INSERT_LIBRARIES");
    find_proof();
    open_nothing();
    init_frame = (void *)replace(@"NSWindow", @"_commonInitFrame:styleMask:backing:defer:", (IMP)hidden_init);
    set_frame = (void *)replace(@"NSWindow", @"_setFrame:", (IMP)hidden_set);
    set_from_server = (void *)replace(@"NSWindow", @"_setFrameCommon:display:fromServer:", (IMP)hidden_from_server);
    set_stashing = (void *)replace(@"NSWindow", @"_setFrameCommon:display:stashSize:", (IMP)hidden_stashing);
    place = (void *)replace(@"NSWindow", @"_oldPlaceWindow:fromServer:", (IMP)hidden_place);
    // The last calls before the window server, for whatever does not come through NSWindow.
    server_frame = (void *)replace(@"NSCGSWindow", @"setFrame:", (IMP)hidden_server_frame);
    server_move = (void *)replace(@"NSCGSWindow", @"moveTo:delta:isChildOfGroupMovement:", (IMP)hidden_server_move);
    for (NSString *name in @[ @"setTransform:option:placement:", @"setWarp:" ]) replace(@"NSCGSWindow", name, (IMP)nothing);
    order = (void *)replace(@"NSWindow", @"_reallyDoOrderWindow:", (IMP)hidden_order);
    set_behavior = (void *)replace(@"NSWindow", @"setCollectionBehavior:", (IMP)pinned);
    set_alpha = (void *)replace(@"NSWindow", @"setAlphaValue:", (IMP)nothing);
    // Tooltips and closing windows set this without going through setAlphaValue:.
    set_opacity = (void *)replace(@"NSCGSWindow", @"setOpacity:", (IMP)transparent);
    replace(@"NSWindow", @"animationBehavior", (IMP)still);
    set_style = (void *)replace(@"NSWindow", @"setStyleMask:", (IMP)hidden_style);
    style_of = (void *)replace(@"NSWindow", @"styleMask", (IMP)windowed_style);
    next_event = (void *)replace(@"NSApplication", @"nextEventMatchingMask:untilDate:inMode:dequeue:", (IMP)hidden_next_event);
    screen_of = (void *)replace(@"NSWindow", @"screen", (IMP)some_screen);
    replace(@"NSWindow", @"constrainFrameRect:toScreen:", (IMP)keep_frame);
    // Not guarded, as it hides nothing.
    method_setImplementation(class_getInstanceMethod(NSApplication.class, @selector(effectiveAppearance)), (IMP)dark_mac);
    replace(@"NSWindow", @"occlusionState", (IMP)visible);
    replace(@"NSWindow", @"makeKeyAndOrderFront:", (IMP)front_without_key);
    replace(@"NSWindow", @"setFrame:display:animate:", (IMP)unanimated);
    for (NSString *name in @[ @"makeKeyWindow", @"_makeKeyRegardlessOfVisibility" ]) replace(@"NSWindow", name, (IMP)nothing);
    for (NSString *name in @[ @"toggleFullScreen:", @"miniaturize:", @"zoom:", @"performWindowDragWithEvent:" ]) refuse(@"NSWindow", name);
    // toggleFullScreen: is one way in; restoration and a new window in front of a full screen app are others.
    replace(@"NSWindow", @"_inFullScreen", (IMP)never);
    replace(@"NSWindow", @"_enterFullScreenModeWithTransition:", (IMP)nothing);
    for (NSString *name in @[ @"_joinFullScreenSpace:usingPosition:withTransition:", @"_enterFullScreenModeOnTileSpaceWithName:takeOwnership:" ])
        replace(@"NSWindow", name, (IMP)never);
    refuse(@"NSView", @"enterFullScreenMode:withOptions:");
    // The window server moves a dragged window itself, past every frame hook above. All of AppKit's drags end in these.
    replace(@"NSWindow", @"isMovable", (IMP)never);
    for (NSString *name in @[ @"_dragWindowRelativeToMouseDown:options:completionHandler:", @"_dragWindowRelativeToMouseDown:options:",
                              @"_beginATUWindowDragForGreenButtonPressAtLocation:", @"_resizeWithEvent:" ])
        replace(@"NSWindow", name, (IMP)nothing);
    replace(@"NSWMWindowCoordinator", @"requestTilingForWindow:tilingPosition:", (IMP)nothing);
    for (NSString *name in @[ @"activate", @"activateIgnoringOtherApps:", @"hide:", @"hideOtherApplications:" ]) refuse(@"NSApplication", name);
    for (NSString *name in @[ @"activateWithOptions:", @"activateFromApplication:options:" ]) refuse(@"NSRunningApplication", name);
    replace(@"NSApplication", @"_activateWithInfo:", (IMP)nothing);
    refuse(@"NSApplication", @"orderFrontCharacterPalette:");
    // These windows belong to other apps, where hidden-proof does not look.
    for (NSString *name in @[ @"openURL:", @"openURL:configuration:completionHandler:", @"openURLs:withApplicationAtURL:configuration:completionHandler:",
                              @"openApplicationAtURL:configuration:completionHandler:", @"activateFileViewerSelectingURLs:", @"selectFile:inFileViewerRootedAtPath:" ])
        refuse(@"NSWorkspace", name);
    replace(@"NSSavePanel", @"runModal", (IMP)no_file);
    for (NSString *name in @[ @"beginWithCompletionHandler:", @"beginSheetModalForWindow:completionHandler:" ]) replace(@"NSSavePanel", name, (IMP)nothing);
    replace(@"NSPersistentUIWindowRestoration", @"pinRestoredWindowToTalagentWindow", (IMP)nothing);
    set_policy = (void *)replace(@"NSApplication", @"setActivationPolicy:", (IMP)without_dock_icon);
    replace(@"NSSound", @"play", (IMP)sounding);
    // hidden-proof reads from this state whether an opaque window is a picture being taken, or until when it was.
    NSString *name = [NSString stringWithFormat:@"hidden.%d", getpid()];
    notify_register_check(name.UTF8String, &pictured);
    CFMessagePortRef port = CFMessagePortCreateLocal(NULL, (__bridge CFStringRef)name, picture, NULL, NULL);
    if (port) CFMessagePortSetDispatchQueue(port, dispatch_queue_create("hidden.picture", DISPATCH_QUEUE_SERIAL));
}
