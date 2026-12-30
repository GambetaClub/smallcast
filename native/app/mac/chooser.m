#import "native.h"
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

void sc_choose_files(uint64_t host, uint64_t event, const uint8_t *title, size_t title_length, const uint8_t *extension, size_t extension_length) {
    @autoreleasepool {
        NSOpenPanel *chooser = [NSOpenPanel openPanel];
        chooser.message = sc_string(title, title_length);
        chooser.appearance = ((__bridge NSWindow *)blood_mac_nswindow(host)).appearance;
        chooser.allowsMultipleSelection = YES;
        chooser.allowedContentTypes = @[ [UTType typeWithFilenameExtension:sc_string(extension, extension_length)] ];
        chooser.level = NSModalPanelWindowLevel;
        chooser.collectionBehavior = NSWindowCollectionBehaviorCanJoinAllSpaces | NSWindowCollectionBehaviorFullScreenAuxiliary;
        [NSApp activate];
        [chooser beginWithCompletionHandler:^(NSModalResponse response) {
            NSArray<NSString *> *paths = response == NSModalResponseOK ? [chooser.URLs valueForKey:@"path"] : @[];
            if (paths.count) sc_deliver(CHOICES, [[paths componentsJoinedByString:@"\0"] dataUsingEncoding:NSUTF8StringEncoding], host, event, 1, 0);
            else blood_ui_post_event(host, event, 0, 0, 0);
        }];
    }
}
