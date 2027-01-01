#import "native.h"

uint64_t sc_started(uint64_t pid);

static size_t give(NSString *text, uint8_t *out, size_t room) {
    NSData *bytes = [text dataUsingEncoding:NSUTF8StringEncoding];
    if (bytes.length > room) return 0;
    [bytes getBytes:out length:bytes.length];
    return bytes.length;
}

// Safari runs from a sealed volume, and stands in /Applications by a link.
static NSString *installed_path(NSURL *bundle) {
    static NSString *const sealed = @"/System/Volumes/Preboot/Cryptexes/App/System/Applications/";
    NSString *path = bundle.path;
    return [path hasPrefix:sealed] ? [@"/Applications/" stringByAppendingString:[path substringFromIndex:sealed.length]] : path;
}

// "pid\tstarted\tpath" for each app that runs and could have a window.
uint64_t sc_open_apps(uint8_t *out, size_t room) {
    @autoreleasepool {
        NSMutableString *all = [NSMutableString new];
        for (NSRunningApplication *app in NSWorkspace.sharedWorkspace.runningApplications) {
            uint64_t started = app.processIdentifier > 0 ? sc_started((uint64_t)app.processIdentifier) : 0;
            NSString *path = installed_path(app.bundleURL);
            if (!started || app.processIdentifier == getpid() || app.activationPolicy == NSApplicationActivationPolicyProhibited || ![path hasSuffix:@".app"]) continue;
            [all appendFormat:@"%d\t%llu\t%@\n", app.processIdentifier, started, path];
        }
        return give(all, out, room);
    }
}

int32_t sc_hide_app(uint64_t pid) {
    enum { LOOKS = 50, APART_US = 10000 };
    @autoreleasepool {
        NSRunningApplication *app = [NSRunningApplication runningApplicationWithProcessIdentifier:(pid_t)pid];
        // Its answer is NO also for an app that it does hide, so ask whether the app is hidden.
        [app hide];
        for (int i = 0; i < LOOKS && !app.hidden; i++) usleep(APART_US);
        return app.hidden;
    }
}

// The name macOS shows for an app in `code`, or nothing when the app has none in that language.
uint64_t sc_app_name(const uint8_t *path, size_t path_length, const uint8_t *code, size_t code_length, uint8_t *out, size_t room) {
    @autoreleasepool {
        NSBundle *app = [NSBundle bundleWithPath:sc_string(path, path_length)];
        // Whoever renames an app, or keeps two of them apart by a file name, sees that name.
        NSString *file = app.bundlePath.lastPathComponent.stringByDeletingPathExtension;
        if (![file isEqual:app.infoDictionary[@"CFBundleDisplayName"]] && ![file isEqual:app.infoDictionary[@"CFBundleName"]]) return 0;
        NSString *language = sc_string(code, code_length);
        // Apple's own apps hold all languages in one file. NSBundle reads it only for the language of this process.
        NSDictionary *all = [NSDictionary dictionaryWithContentsOfURL:[app.resourceURL URLByAppendingPathComponent:@"InfoPlist.loctable"] error:nil];
        NSString *nearest = [NSBundle preferredLocalizationsFromArray:all ? all.allKeys : app.localizations forPreferences:@[ language ]].firstObject;
        if (![nearest hasPrefix:[language substringToIndex:2]]) return 0;
        NSDictionary *texts = all[nearest];
        if (!all) {
            NSURL *strings = [app URLForResource:@"InfoPlist" withExtension:@"strings" subdirectory:nil localization:nearest];
            texts = strings ? [NSDictionary dictionaryWithContentsOfURL:strings error:nil] : nil;
        }
        NSString *name = texts[@"CFBundleDisplayName"] ?: texts[@"CFBundleName"];
        if (![name isKindOfClass:NSString.class]) return 0;
        // Some hold soft hyphens, which nobody types.
        return give([name stringByReplacingOccurrencesOfString:@"\u00ad" withString:@""], out, room);
    }
}

// "default\tname\tpath" for each app that can open the file, the default one first and the others by name.
uint64_t sc_openers(const uint8_t *bytes, size_t length, uint8_t *out, size_t room) {
    enum { MOST = 64 };
    @autoreleasepool {
        NSURL *file = [NSURL fileURLWithPath:sc_string(bytes, length)];
        NSURL *first = [NSWorkspace.sharedWorkspace URLForApplicationToOpenURL:file];
        NSMutableArray<NSArray<NSString *> *> *others = [NSMutableArray new];
        NSMutableSet<NSString *> *seen = [NSMutableSet new];
        NSMutableString *all = [NSMutableString new];
        NSString *(^name_of)(NSURL *) = ^(NSURL *app) {
            NSString *name = [NSFileManager.defaultManager displayNameAtPath:app.path];
            return [name.pathExtension isEqualToString:@"app"] ? name.stringByDeletingPathExtension : name;
        };
        if (first) {
            [seen addObject:installed_path(first)];
            [all appendFormat:@"1\t%@\t%@\n", name_of(first), installed_path(first)];
        }
        for (NSURL *app in [NSWorkspace.sharedWorkspace URLsForApplicationsToOpenURL:file]) {
            if ([seen containsObject:installed_path(app)]) continue;
            [seen addObject:installed_path(app)];
            [others addObject:@[ name_of(app), installed_path(app) ]];
        }
        [others sortUsingComparator:^(NSArray<NSString *> *a, NSArray<NSString *> *b) { return [a[0] localizedCaseInsensitiveCompare:b[0]]; }];
        for (NSUInteger i = 0; i < others.count && i < MOST - 1; i++) [all appendFormat:@"0\t%@\t%@\n", others[i][0], others[i][1]];
        return give(all, out, room);
    }
}
