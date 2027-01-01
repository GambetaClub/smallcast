#import "native.h"

@interface Question : NSObject
@property NSAlert *alert;
@property uint64_t host, event;
@property int64_t number;
@end

static Question *open_question;

@implementation Question
- (void)answered:(NSButton *)button {
    [self.alert.window orderOut:nil];
    blood_ui_post_event(self.host, self.event, 0, self.number, button == self.alert.buttons.firstObject);
    open_question = nil;
}
@end

void sc_ask(uint64_t host, uint64_t event, int64_t number, const uint8_t *title, size_t title_length, const uint8_t *detail, size_t detail_length, const uint8_t *yes, size_t yes_length, const uint8_t *no, size_t no_length) {
    @autoreleasepool {
        if (open_question) [open_question answered:nil];
        Question *question = open_question = [Question new];
        question.host = host;
        question.event = event;
        question.number = number;
        NSAlert *alert = question.alert = [NSAlert new];
        alert.alertStyle = NSAlertStyleWarning;
        alert.window.appearance = ((__bridge NSWindow *)blood_mac_nswindow(host)).appearance;
        alert.messageText = sc_string(title, title_length);
        alert.informativeText = sc_string(detail, detail_length);
        NSButton *go = [alert addButtonWithTitle:sc_string(yes, yes_length)], *cancel = [alert addButtonWithTitle:sc_string(no, no_length)];
        go.hasDestructiveAction = YES;
        [alert layout];
        // Return must do nothing: the Return that chose the command can still be held down.
        go.keyEquivalent = @"";
        cancel.keyEquivalent = @"\033";
        for (NSButton *button in alert.buttons) {
            button.target = question;
            button.action = @selector(answered:);
        }
        // Not runModal, which would keep the panel from answering its shortcut until the user chose.
        alert.window.level = NSModalPanelWindowLevel;
        alert.window.collectionBehavior = NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorFullScreenAuxiliary;
        [alert.window center];
        [NSApp activate];
        [alert.window makeKeyAndOrderFront:nil];
    }
}
