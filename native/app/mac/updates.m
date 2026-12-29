#import "native.h"

enum { CURRENT, FOUND, SHOWN, FAILED, NOTICE };
enum { INFORMATION = 2, NO_UPDATE = 1001, ON_NEWEST = 1, ON_NEWER = 2 };

// Sparkle is loaded at run time and not linked, because only a release carries it. These are parts of SPUUpdater.h and SUAppcastItem.h.
@protocol Updater
- (instancetype)initWithHostBundle:(NSBundle *)host applicationBundle:(NSBundle *)application userDriver:(id)driver delegate:(id)delegate;
- (BOOL)startUpdater:(NSError **)error;
- (void)checkForUpdates;
- (void)checkForUpdatesInBackground;
- (void)checkForUpdateInformation;
@property BOOL automaticallyChecksForUpdates;
@property(readonly) BOOL canCheckForUpdates, sessionInProgress;
@end
@protocol UserDriver
- (instancetype)initWithHostBundle:(NSBundle *)host delegate:(id)delegate;
@end
@protocol Update
@property(readonly) NSString *displayVersionString;
@end

@interface Updates : NSObject
@property uint64_t host, event;
@property id<Updater> updater;
@property id<UserDriver> driver;
// The number of the request that waits for an answer.
@property int64_t asked;
// Whether the user has asked, and so must hear of a failure.
@property BOOL wanted;
@property NSString *found;
@property(copy) void (^install)(void);
@end

@implementation Updates
- (instancetype)initWithHost:(uint64_t)host event:(uint64_t)event automatic:(BOOL)automatic {
    self = [super init];
    self.host = host;
    self.event = event;
    NSBundle *app = NSBundle.mainBundle;
    NSBundle *sparkle = [NSBundle bundleWithURL:[app.privateFrameworksURL URLByAppendingPathComponent:@"Sparkle.framework"]];
    if (![sparkle load]) return self;
    self.driver = [(id<UserDriver>)[[sparkle classNamed:@"SPUStandardUserDriver"] alloc] initWithHostBundle:app delegate:self];
    self.updater = [(id<Updater>)[[sparkle classNamed:@"SPUUpdater"] alloc] initWithHostBundle:app applicationBundle:app userDriver:self.driver delegate:self];
    self.updater.automaticallyChecksForUpdates = automatic;
    NSError *error;
    if (![self.updater startUpdater:&error]) {
        NSLog(@"smallcast: updates: %@", error);
        self.updater = nil;
    }
    return self;
}

- (void)tell:(int64_t)what text:(NSString *)text {
    sc_deliver(UPDATES, [text dataUsingEncoding:NSUTF8StringEncoding], self.host, self.event, what, self.asked);
}

- (void)answer:(int64_t)what text:(NSString *)text {
    if (self.asked) [self tell:what text:text];
    self.asked = 0;
}

- (void)look {
    if (!self.updater) [self answer:FAILED text:@"this copy was built from the source and does not update itself"];
    else if (self.updater.sessionInProgress && self.updater.canCheckForUpdates) {
        [self answer:SHOWN text:self.found];
        [self.updater checkForUpdates];
    } else if (self.found) [self answer:FOUND text:self.found];
    else if (!self.updater.sessionInProgress) [self.updater checkForUpdateInformation];
}

- (void)updater:(__unused id)updater didFindValidUpdate:(id<Update>)update {
    self.found = update.displayVersionString;
    [self answer:FOUND text:self.found];
}

- (void)updaterDidNotFindUpdate:(__unused id)updater error:(NSError *)error {
    NSInteger reason = [error.userInfo[@"SUNoUpdateFoundReason"] integerValue];
    if (reason == ON_NEWEST || reason == ON_NEWER) [self answer:CURRENT text:[NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleShortVersionString"]];
}

// The answer comes from a look that installs nothing, as Sparkle would follow an install by the user with windows of its own.
- (void)updater:(__unused id)updater didFinishUpdateCycleForUpdateCheck:(NSInteger)check error:(NSError *)error {
    if (check == INFORMATION && self.found) {
        [self.updater checkForUpdatesInBackground];
        return;
    }
    if (error) [self answer:FAILED text:error.localizedDescription];
    if (self.found && self.wanted && error && error.code != NO_UPDATE) [self tell:NOTICE text:[NSString stringWithFormat:@"smallcast %@ was not installed: %@", self.found, error.localizedDescription]];
    self.found = nil;
    self.wanted = NO;
}

// After each check Sparkle is busy for a moment, and a question asked then has waited until here.
- (void)updater:(__unused id)updater willScheduleUpdateCheckAfterDelay:(__unused NSTimeInterval)delay {
    if (self.asked) [self look];
}

- (BOOL)updater:(__unused id)updater willInstallUpdateOnQuit:(__unused id)update immediateInstallationBlock:(void (^)(void))install {
    self.install = install;
    return YES;
}

// Only an update that needs the user gets this far, such as one that needs a password. Its window waits until they ask.
- (BOOL)supportsGentleScheduledUpdateReminders { return YES; }
- (BOOL)standardUserDriverShouldHandleShowingScheduledUpdate:(__unused id)update andInImmediateFocus:(__unused BOOL)focus { return NO; }
- (void)standardUserDriverWillHandleShowingUpdate:(BOOL)handles forUpdate:(id<Update>)update state:(__unused id)state {
    if (!handles) [self tell:NOTICE text:[NSString stringWithFormat:@"smallcast %@ needs your permission. Run Check for Updates to install it.", update.displayVersionString]];
}
@end

static Updates *updates;
static NSString *const UPDATED = @"updated";

// Sparkle opens the new version the way Finder does, which makes it the active app: the focus goes back at once.
static void give_back_focus(void) {
    if (![NSUserDefaults.standardUserDefaults boolForKey:UPDATED]) return;
    [NSUserDefaults.standardUserDefaults removeObjectForKey:UPDATED];
    if (NSApp.active) {
        [NSApp hide:nil];
        return;
    }
    id watch = [NSNotificationCenter.defaultCenter addObserverForName:NSApplicationDidBecomeActiveNotification object:nil queue:nil usingBlock:^(__unused NSNotification *note) {
        if (!NSApp.keyWindow) [NSApp hide:nil];
    }];
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 3 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{ [NSNotificationCenter.defaultCenter removeObserver:watch]; });
}

void sc_follow_updates(uint64_t host, uint64_t event, int32_t automatic) {
    @autoreleasepool {
        if (!updates) {
            updates = [[Updates alloc] initWithHost:host event:event automatic:automatic != 0];
            give_back_focus();
        }
        if (updates.updater.automaticallyChecksForUpdates != (automatic != 0)) updates.updater.automaticallyChecksForUpdates = automatic != 0;
    }
}

void sc_check_updates(uint64_t host, uint64_t event, int64_t number) {
    @autoreleasepool {
        if (!updates) updates = [[Updates alloc] initWithHost:host event:event automatic:NO];
        updates.asked = number;
        updates.wanted = YES;
        [updates look];
    }
}

// Only while no window of the app is open and nobody has touched the Mac for so many seconds. The app gets the event to quit, and starts again.
void sc_install_update(uint64_t away_s) {
    if (!updates.install || CGEventSourceSecondsSinceLastEventType(kCGEventSourceStateHIDSystemState, kCGAnyInputEventType) < away_s) return;
    for (NSWindow *window in NSApp.windows)
        if (window.visible && window.canBecomeKeyWindow) return;
    void (^install)(void) = updates.install;
    updates.install = nil;
    [NSUserDefaults.standardUserDefaults setBool:YES forKey:UPDATED];
    install();
}
