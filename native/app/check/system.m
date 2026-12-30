#import <AppKit/AppKit.h>
#import <Carbon/Carbon.h>
#import <ServiceManagement/ServiceManagement.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#import <crt_externs.h>
#import <dlfcn.h>
#import <libproc.h>
#import <objc/runtime.h>

extern int32_t sc_key_for_v(TISInputSourceRef keyboard);
extern CGEventRef sc_command_key(int32_t key, bool down);
extern CFTypeRef _LSGetCurrentApplicationASN(void);
extern OSStatus _LSSetApplicationInformationItem(int session, CFTypeRef app, CFStringRef key, CFTypeRef value, void *info);

@interface NSApplication (Hiding)
- (void)_doHide;
@end

static NSPasteboard *own;
static NSArray<NSDraggingItem *> *dragged;
static NSEvent *pull;
static id<NSDraggingSource> source;
static _Atomic NSInteger logs_in;
static _Atomic bool refuses_login;
static _Atomic bool program_is_gone;
static NSPasteboard *(*general)(id, SEL);

static void stand_in(Class class, SEL name, id block) { method_setImplementation(class_getInstanceMethod(class, name), imp_implementationWithBlock(block)); }

static void nothing(void) {}

static BOOL set_login(NSInteger to, NSError **error) {
    if (refuses_login) {
        *error = [NSError errorWithDomain:@"check" code:1 userInfo:@{ NSLocalizedDescriptionKey : @"Not allowed – ask someone" }];
        return NO;
    }
    logs_in = to;
    return YES;
}

@interface Chooser : NSObject
@property(copy) NSString *message;
@property BOOL allowsMultipleSelection;
@property(copy) NSArray<UTType *> *allowedContentTypes;
@property NSInteger level;
@property(strong) NSAppearance *appearance;
@property NSWindowCollectionBehavior collectionBehavior;
@property(copy) NSArray<NSURL *> *URLs;
@property(copy) void (^answer)(NSModalResponse);
@end

static Chooser *chooser;

@implementation Chooser
- (void)beginWithCompletionHandler:(void (^)(NSModalResponse))answer { self.answer = answer; }
@end

static Chooser *new_chooser(__unused id self, __unused SEL name) { return chooser = [Chooser new]; }

// AppKit asks for it itself at every key, without reading it.
static NSPasteboard *guarded_general(id self, SEL name) {
    Dl_info from;
    if (dladdr(__builtin_return_address(0), &from) && from.dli_fbase != _NSGetMachExecuteHeader()) return general(self, name);
    fprintf(stderr, "check: the app asked for the user's own pasteboard\n");
    exit(1);
}

@interface NSObject (Updates)
- (void)setHost:(uint64_t)host;
- (BOOL)updater:(id)updater willInstallUpdateOnQuit:(id)update immediateInstallationBlock:(void (^)(void))install;
@end
static id updates;

// Nothing in a check may reach the user's clipboard, login items, screen or mouse, not even by mistake.
void ck_guard(void) {
    general = (void *)method_setImplementation(class_getClassMethod(NSPasteboard.class, @selector(generalPasteboard)), (IMP)guarded_general);
    stand_in(SMAppService.class, @selector(status), ^NSInteger(__unused id self) { return logs_in; });
    stand_in(SMAppService.class, @selector(registerAndReturnError:), ^BOOL(__unused id self, NSError **error) { return set_login(SMAppServiceStatusEnabled, error); });
    stand_in(SMAppService.class, @selector(unregisterAndReturnError:), ^BOOL(__unused id self, NSError **error) { return set_login(SMAppServiceStatusNotRegistered, error); });
    SEL executable = @selector(isExecutableFileAtPath:);
    BOOL (*is_executable)(id, SEL, NSString *) = (void *)[NSFileManager instanceMethodForSelector:executable];
    stand_in(NSFileManager.class, executable, ^BOOL(id self, NSString *path) { return [path hasPrefix:@"/Applications/smallcast.app/"] ? !program_is_gone : is_executable(self, executable, path); });
    method_setImplementation(class_getClassMethod(NSOpenPanel.class, @selector(openPanel)), (IMP)new_chooser);
    stand_in(NSView.class, @selector(beginDraggingSessionWithItems:event:source:), ^id(__unused id self, NSArray *items, NSEvent *event, id from) {
        dragged = items;
        pull = event;
        source = from;
        return nil;
    });
    Class follower = NSClassFromString(@"Updates");
    void (*set_host)(id, SEL, uint64_t) = (void *)[follower instanceMethodForSelector:@selector(setHost:)];
    stand_in(follower, @selector(setHost:), ^(id self, uint64_t host) {
        updates = self;
        set_host(self, @selector(setHost:), host);
    });
    Class window = [NSAlert new].window.class;
    for (NSString *name in @[ @"makeKeyAndOrderFront:", @"orderFront:", @"orderFrontRegardless" ]) class_replaceMethod(window, NSSelectorFromString(name), (IMP)nothing, "v@:@");
}

static bool unhidden;

// What `open -j` leaves for -[NSApplication init] to read. macOS knows a process from its first question on.
void ck_start_hidden(void) {
    @autoreleasepool {
        [NSUserDefaults.standardUserDefaults registerDefaults:@{ @"NSTreatUnknownArgumentsAsOpen" : @"NO" }];
        [NSNotificationCenter.defaultCenter addObserverForName:NSApplicationDidUnhideNotification object:nil queue:nil usingBlock:^(__unused NSNotification *note) { unhidden = true; }];
        ProcessSerialNumber number;
        GetCurrentProcess(&number);
        _LSSetApplicationInformationItem(-2, _LSGetCurrentApplicationASN(), CFSTR("LSLaunchedHidden"), kCFBooleanTrue, NULL);
    }
}

int32_t ck_was_hidden(void) { return unhidden || NSApp.hidden; }

// Where the hiding by macOS ends up; the hidden library refuses hide:.
int32_t ck_hide(void) {
    [NSApp _doHide];
    return NSApp.hidden;
}

uint64_t ck_board(uint8_t *name, size_t room) {
    if (!own) own = [NSPasteboard pasteboardWithUniqueName];
    NSUInteger used = 0;
    [own.name getBytes:name maxLength:room usedLength:&used encoding:NSUTF8StringEncoding options:0 range:NSMakeRange(0, own.name.length) remainingRange:NULL];
    return used;
}

void ck_release_board(void) { [own releaseGlobally]; }

int32_t ck_login(void) { return (int32_t)logs_in; }

void ck_refuse_login(int32_t refuses) { refuses_login = refuses; }

void ck_lose_program(int32_t gone) { program_is_gone = gone; }

int32_t ck_is_choosing(const uint8_t *bytes, size_t length) {
    @autoreleasepool {
        NSString *what = [NSString stringWithFormat:@"%@|%@", chooser.message, chooser.allowedContentTypes.firstObject.preferredFilenameExtension];
        return chooser.answer && chooser.allowsMultipleSelection && [what isEqual:[[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding]];
    }
}

// One path on each line, none for a cancel.
void ck_choose(const uint8_t *bytes, size_t length) {
    @autoreleasepool {
        NSMutableArray *urls = [NSMutableArray new];
        for (NSString *path in [[[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding] componentsSeparatedByString:@"\n"])
            if (path.length) [urls addObject:[NSURL fileURLWithPath:path]];
        chooser.URLs = urls;
        void (^answer)(NSModalResponse) = chooser.answer;
        chooser.answer = nil;
        answer(urls.count ? NSModalResponseOK : NSModalResponseCancel);
    }
}

int32_t ck_shortcut_taken(uint32_t key, uint32_t carbon) {
    EventHotKeyRef ref = NULL;
    OSStatus status = RegisterEventHotKey(key, carbon, (EventHotKeyID){ 'chck', 1 }, GetApplicationEventTarget(), 0, &ref);
    if (ref) UnregisterEventHotKey(ref);
    return status == eventHotKeyExistsErr;
}

static TISInputSourceRef keyboard(NSString *name) {
    NSArray *found = CFBridgingRelease(TISCreateInputSourceList((__bridge CFDictionaryRef)@{ (__bridge NSString *)kTISPropertyInputSourceID : [@"com.apple.keylayout." stringByAppendingString:name] }, true));
    return (TISInputSourceRef)CFBridgingRetain(found.firstObject);
}

int32_t ck_v_key(const uint8_t *bytes, size_t length) {
    @autoreleasepool {
        TISInputSourceRef layout = keyboard([[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding]);
        if (!layout) return -2;
        int32_t key = sc_key_for_v(layout);
        CFRelease(layout);
        return key;
    }
}

int32_t ck_is_command_v(int32_t down) {
    @autoreleasepool {
        CGEventRef made = sc_command_key(kVK_ANSI_V, down);
        NSEvent *event = [NSEvent eventWithCGEvent:made];
        CFRelease(made);
        NSEventModifierFlags held = event.modifierFlags & NSEventModifierFlagDeviceIndependentFlagsMask;
        return event.type == (down ? NSEventTypeKeyDown : NSEventTypeKeyUp) && event.keyCode == kVK_ANSI_V && held == NSEventModifierFlagCommand;
    }
}

int32_t ck_drag_is_right(void) {
    if (dragged.count != 1 || pull.type != NSEventTypeLeftMouseDragged) return 0;
    [own clearContents];
    [own writeObjects:@[ (id<NSPasteboardWriting>)dragged[0].item ]];
    BOOL copies = YES;
    for (NSNumber *where in @[ @(NSDraggingContextOutsideApplication), @(NSDraggingContextWithinApplication) ])
        copies &= [source draggingSession:(id)NSNull.null sourceOperationMaskForDraggingContext:where.integerValue] == NSDragOperationCopy;
    return copies && dragged[0].imageComponents.count > 0;
}

void ck_drop(int32_t taken) { [source draggingSession:(id)NSNull.null endedAtPoint:NSZeroPoint operation:taken ? NSDragOperationCopy : NSDragOperationNone]; }

static NSWindow *question(void) {
    for (NSWindow *window in NSApp.windows)
        if ([window isKindOfClass:NSPanel.class] && window.level == NSModalPanelWindowLevel) return window;
    return nil;
}

static NSButton *button(NSView *view, NSString *title) {
    if ([view isKindOfClass:NSButton.class] && [((NSButton *)view).title isEqualToString:title]) return (NSButton *)view;
    for (NSView *child in view.subviews) {
        NSButton *found = button(child, title);
        if (found) return found;
    }
    return nil;
}

int32_t ck_click(const uint8_t *bytes, size_t length) {
    @autoreleasepool {
        NSButton *found = button(question().contentView, [[NSString alloc] initWithBytes:bytes length:length encoding:NSUTF8StringEncoding]);
        [found performClick:nil];
        return found != nil;
    }
}

int32_t ck_is_asking(void) {
    @autoreleasepool {
        return question() != nil;
    }
}

void ck_type_answer(uint32_t code, uint32_t character) {
    @autoreleasepool {
        unichar one = (unichar)character;
        NSString *text = [NSString stringWithCharacters:&one length:1];
        for (NSNumber *type in @[ @(NSEventTypeKeyDown), @(NSEventTypeKeyUp) ])
            [question() sendEvent:[NSEvent keyEventWithType:type.unsignedIntegerValue location:NSZeroPoint modifierFlags:0 timestamp:0 windowNumber:question().windowNumber
                                                      context:nil characters:text charactersIgnoringModifiers:text isARepeat:NO keyCode:(unsigned short)code]];
    }
}

void ck_look(int32_t light) { NSApp.appearance = [NSAppearance appearanceNamed:light ? NSAppearanceNameAqua : NSAppearanceNameDarkAqua]; }

uint64_t ck_wakeups(void) {
    struct rusage_info_v4 used;
    proc_pid_rusage(getpid(), RUSAGE_INFO_V4, (rusage_info_t *)&used);
    return used.ri_interrupt_wkups;
}

static uint64_t pastes;
static bool may_paste = true;

void ck_allow_paste(int32_t on) { may_paste = on; }

int32_t ck_paste(void) {
    pastes += may_paste;
    return may_paste;
}

uint64_t ck_pastes(void) { return pastes; }

static _Atomic uint64_t reads[2], killed[4], hangs_from;

uint64_t ck_read(uint32_t of) {
    uint64_t n = ++reads[of];
    while (of == 0 && hangs_from && n >= hangs_from) usleep(1000);
    return n;
}

uint64_t ck_reads(uint32_t of) { return reads[of]; }
// Holds back every reading of the system from this one on; 0 holds back none.
void ck_hang_disk(uint64_t from) { hangs_from = from; }

// Only writes down which process it should have ended.
void ck_kill(uint64_t pid, uint64_t started, uint64_t force) {
    killed[1] = pid;
    killed[2] = started;
    killed[3] = force;
    killed[0]++;
}

uint64_t ck_killed(uint32_t what) { return killed[what]; }

void ck_forget(void) {
    for (int i = 0; i < 4; i++) killed[i] = 0;
}

static uint64_t installs;

// What Sparkle does once an update is ready.
void ck_stage_update(void) { [updates updater:nil willInstallUpdateOnQuit:nil immediateInstallationBlock:^{ installs++; }]; }

uint64_t ck_installs(void) { return installs; }

uint64_t ck_home(uint8_t *out, size_t room) { return strlcpy((char *)out, getenv("HOME"), room); }

// One write to a file that is only added to, as every lane does this.
void ck_write_down(const uint8_t *bytes, size_t length) {
    @autoreleasepool {
        int log = open([@(getenv("HOME")) stringByAppendingPathComponent:@"machine.log"].fileSystemRepresentation, O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC, 0600);
        if (log < 0 || write(log, bytes, length) != (ssize_t)length) abort();
        close(log);
    }
}
