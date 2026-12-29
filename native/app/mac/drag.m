#import "native.h"

static const CGFloat ICON = 32;

@interface FileDrag : NSObject <NSDraggingSource>
@property uint64_t host, event;
@end

static FileDrag *running;

@implementation FileDrag
- (NSDragOperation)draggingSession:(__unused NSDraggingSession *)session sourceOperationMaskForDraggingContext:(__unused NSDraggingContext)context {
    return NSDragOperationCopy;
}
- (void)draggingSession:(__unused NSDraggingSession *)session endedAtPoint:(__unused NSPoint)point operation:(NSDragOperation)operation {
    running = nil;
    blood_ui_post_event(self.host, self.event, 0, operation != NSDragOperationNone, 0);
}
@end

void sc_drag_file(uint64_t host, uint64_t event, const uint8_t *bytes, size_t length) {
    @autoreleasepool {
        NSString *path = sc_string(bytes, length);
        NSWindow *panel = (__bridge NSWindow *)blood_mac_nswindow(host);
        NSPoint mouse = panel.mouseLocationOutsideOfEventStream;
        NSEvent *pull = [NSEvent mouseEventWithType:NSEventTypeLeftMouseDragged location:mouse modifierFlags:0 timestamp:NSProcessInfo.processInfo.systemUptime
                                       windowNumber:panel.windowNumber context:nil eventNumber:0 clickCount:1 pressure:1];
        NSPoint at = [panel.contentView convertPoint:mouse fromView:nil];
        NSDraggingItem *item = [[NSDraggingItem alloc] initWithPasteboardWriter:[NSURL fileURLWithPath:path]];
        [item setDraggingFrame:NSMakeRect(at.x - ICON / 2, at.y - ICON / 2, ICON, ICON) contents:[NSWorkspace.sharedWorkspace iconForFile:path]];
        running = [FileDrag new];
        running.host = host;
        running.event = event;
        [panel.contentView beginDraggingSessionWithItems:@[ item ] event:pull source:running];
    }
}

int32_t sc_is_dragging(void) { return running != nil; }
