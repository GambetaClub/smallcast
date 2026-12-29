#import "native.h"
#import <ServiceManagement/ServiceManagement.h>

int64_t sc_login_status(void) { return SMAppService.mainAppService.status; }

int64_t sc_set_login(int32_t on, uint8_t *why, size_t room) {
    @autoreleasepool {
        NSError *error;
        SMAppService *app = SMAppService.mainAppService;
        if (on ? [app registerAndReturnError:&error] : [app unregisterAndReturnError:&error]) return -1;
        NSUInteger used = 0;
        NSString *said = error.localizedDescription;
        [said getBytes:why maxLength:room usedLength:&used encoding:NSUTF8StringEncoding options:0 range:NSMakeRange(0, said.length) remainingRange:NULL];
        return (int64_t)used;
    }
}

// The program that the old agent starts, if the file is one.
static NSString *old_program(const uint8_t *agent, size_t length) {
    NSDictionary *job = [NSDictionary dictionaryWithContentsOfURL:[NSURL fileURLWithPath:sc_string(agent, length)] error:NULL];
    id arguments = job[@"ProgramArguments"];
    id program = job[@"Program"] ?: ([arguments isKindOfClass:NSArray.class] ? [arguments firstObject] : nil);
    BOOL ours = [job[@"Label"] isEqual:@"smallcast"] && [program isKindOfClass:NSString.class] && [program hasPrefix:@"/Applications/smallcast.app/"];
    return ours ? program : nil;
}

int32_t sc_is_old_agent(const uint8_t *agent, size_t length) {
    @autoreleasepool { return old_program(agent, length) != nil; }
}

int32_t sc_old_agent_starts(const uint8_t *agent, size_t length) {
    @autoreleasepool {
        NSString *program = old_program(agent, length);
        return program && [NSFileManager.defaultManager isExecutableFileAtPath:program];
    }
}
