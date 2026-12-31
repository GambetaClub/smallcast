#import "native.h"
#import <Quartz/Quartz.h>

@interface Preview : NSObject <QLPreviewPanelDataSource, QLPreviewPanelDelegate>
@property NSURL *file;
@property uint64_t host, event;
@end

static Preview *open_preview;

// Closing gives the keys back to the panel. Leaving for another app hides that too.
static void end_preview(BOOL left) {
    Preview *preview = open_preview;
    if (!preview) return;
    open_preview = nil;
    [NSNotificationCenter.defaultCenter removeObserver:preview];
    [QLPreviewPanel.sharedPreviewPanel orderOut:nil];
    if (!left) [(__bridge NSWindow *)blood_mac_nswindow(preview.host) makeKeyAndOrderFront:nil];
    blood_ui_post_event(preview.host, preview.event, 0, left, 0);
}

@implementation Preview
- (NSInteger)numberOfPreviewItemsInPreviewPanel:(__unused QLPreviewPanel *)panel { return 1; }
- (id<QLPreviewItem>)previewPanel:(__unused QLPreviewPanel *)panel previewItemAtIndex:(__unused NSInteger)index { return self.file; }
- (BOOL)previewPanel:(__unused QLPreviewPanel *)panel handleEvent:(NSEvent *)event {
    if (event.type != NSEventTypeKeyDown) return NO;
    NSEventModifierFlags held = event.modifierFlags & (NSEventModifierFlagCommand | NSEventModifierFlagShift | NSEventModifierFlagOption | NSEventModifierFlagControl);
    NSString *key = event.charactersIgnoringModifiers.lowercaseString;
    if (!(held == NSEventModifierFlagCommand && [key isEqualToString:@"y"]) && !(held == 0 && [key isEqualToString:@" "])) return NO;
    end_preview(NO);
    return YES;
}
- (void)closed:(__unused NSNotification *)note { end_preview(NO); }
- (void)left:(__unused NSNotification *)note { end_preview(YES); }
@end

int32_t sc_preview(uint64_t host, uint64_t event, const uint8_t *bytes, size_t length) {
    @autoreleasepool {
        NSString *path = sc_string(bytes, length);
        if (![NSFileManager.defaultManager fileExistsAtPath:path]) return 0;
        QLPreviewPanel *panel = QLPreviewPanel.sharedPreviewPanel;
        NSWindow *under = (__bridge NSWindow *)blood_mac_nswindow(host);
        Preview *preview = open_preview = [Preview new];
        preview.file = [NSURL fileURLWithPath:path];
        preview.host = host;
        preview.event = event;
        panel.dataSource = preview;
        panel.delegate = preview;
        panel.hidesOnDeactivate = NO;
        panel.collectionBehavior = NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorFullScreenAuxiliary;
        [NSNotificationCenter.defaultCenter addObserver:preview selector:@selector(closed:) name:NSWindowWillCloseNotification object:panel];
        [NSNotificationCenter.defaultCenter addObserver:preview selector:@selector(left:) name:NSApplicationDidResignActiveNotification object:nil];
        [panel reloadData];
        // Quick Look takes its keys only in the active app.
        [NSApp activate];
        [panel makeKeyAndOrderFront:nil];
        // It sets its own level while it opens, which is under the panel.
        dispatch_async(dispatch_get_main_queue(), ^{ panel.level = under.level + 1; });
        panel.level = under.level + 1;
        return 1;
    }
}

int32_t sc_is_previewing(void) { return open_preview != nil; }
