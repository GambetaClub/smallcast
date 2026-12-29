// usage: updater <case>
// The updates of the app without its panel: a program with no window at all, so it needs no hiding, and may start an installer.
#import "../mac/native.h"

extern void sc_follow_updates(uint64_t host, uint64_t event, int32_t automatic);
extern void sc_check_updates(uint64_t host, uint64_t event, int64_t number);
extern void sc_install_update(uint64_t away_s);

void sc_deliver(__unused uint32_t to, NSData *text, __unused uint64_t host, __unused uint64_t event, int64_t kind, __unused int64_t number) {
    FILE *said = fopen([NSHomeDirectory() stringByAppendingPathComponent:@"said"].UTF8String, "a");
    fprintf(said, "%lld %.*s\n", kind, (int)text.length, (const char *)text.bytes);
    fclose(said);
}

int main(int count, char **words) {
    @autoreleasepool {
        // macOS gives an app that starts again after an update no arguments.
        NSString *what = count > 1 ? @(words[1]) : @"again";
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
        BOOL alone = [what isEqual:@"alone"] || [what isEqual:@"quit"];
        sc_follow_updates(0, 0, alone);
        if (!alone) sc_check_updates(0, 0, 1);
        if (![what isEqual:@"quit"]) [NSTimer scheduledTimerWithTimeInterval:0.1 repeats:YES block:^(__unused NSTimer *timer) { sc_install_update(0); }];
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 15 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{ [NSApp terminate:nil]; });
        [NSApp run];
    }
}
