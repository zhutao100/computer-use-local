#import <AppKit/AppKit.h>
#import <ApplicationServices/ApplicationServices.h>
#import <Security/Security.h>
#import <sys/stat.h>
#import <unistd.h>

static NSDictionary *accessibilityProbe(void) {
    AXUIElementRef root = AXUIElementCreateSystemWide();
    AXUIElementSetMessagingTimeout(root, 1);
    CFTypeRef application = NULL;
    AXError error = AXUIElementCopyAttributeValue(root, kAXFocusedApplicationAttribute, &application);
    if (application) CFRelease(application);
    CFRelease(root);
    return @{
        @"preflight": AXIsProcessTrusted() ? @YES : @NO,
        @"api_error": @(error),
        @"operational": error == kAXErrorSuccess ? @YES : @NO
    };
}

static NSDictionary *identity(void) {
    SecCodeRef code = NULL;
    CFDictionaryRef information = NULL;
    OSStatus result = SecCodeCopySelf(kSecCSDefaultFlags, &code);
    OSStatus validity = result;
    if (result == errSecSuccess) {
        validity = SecCodeCheckValidity(code, kSecCSDefaultFlags, NULL);
        result = SecCodeCopySigningInformation((SecStaticCodeRef)code,
            kSecCSSigningInformation | kSecCSDynamicInformation, &information);
        CFRelease(code);
    }
    NSDictionary *signing = CFBridgingRelease(information);
    NSData *hash = signing[(__bridge NSString *)kSecCodeInfoUnique];
    NSMutableString *hex = [NSMutableString string];
    const unsigned char *bytes = hash.bytes;
    for (NSUInteger index = 0; index < hash.length; index++) [hex appendFormat:@"%02x", bytes[index]];
    struct stat console;
    uid_t consoleUID = stat("/dev/console", &console) == 0 ? console.st_uid : (uid_t)-1;
    return @{
        @"bundle_path": NSBundle.mainBundle.bundleURL.URLByResolvingSymlinksInPath.path ?: @"",
        @"executable_path": NSBundle.mainBundle.executableURL.URLByResolvingSymlinksInPath.path ?: @"",
        @"cdhash": hex, @"signing_error": @(result), @"validity_error": @(validity),
        @"signing_identifier": signing[(__bridge NSString *)kSecCodeInfoIdentifier] ?: @"",
        @"uid": @(getuid()), @"effective_uid": @(geteuid()), @"console_uid": @(consoleUID)
    };
}

static NSDictionary *permissions(void) {
    return @{
        @"accessibility": AXIsProcessTrusted() ? @YES : @NO,
        @"screen_capture": @(CGPreflightScreenCaptureAccess()),
        @"post_event": @(CGPreflightPostEventAccess())
    };
}

static void report(NSString *path, NSString *state, NSString *detail) {
    NSDictionary *value = @{
        @"state": state, @"detail": detail, @"pid": @(getpid()),
        @"bundle_identifier": NSBundle.mainBundle.bundleIdentifier ?: @"",
        @"permissions": permissions(), @"accessibility_probe": accessibilityProbe(),
        @"identity": identity()
    };
    NSData *data = [NSJSONSerialization dataWithJSONObject:value options:0 error:nil];
    [data writeToFile:path options:NSDataWritingAtomic error:nil];
}

static id attribute(AXUIElementRef element, CFStringRef name) {
    CFTypeRef value = NULL;
    if (AXUIElementCopyAttributeValue(element, name, &value) != kAXErrorSuccess) return nil;
    return CFBridgingRelease(value);
}

static NSArray *scan(AXUIElementRef root, CFStringRef key, NSString *value,
                     NSString *role, BOOL firstOnly) {
    NSMutableArray *result = [NSMutableArray array];
    NSMutableArray *queue = [NSMutableArray arrayWithObject:(__bridge id)root];
    NSMutableSet *seen = [NSMutableSet setWithObject:(__bridge id)root];
    for (NSUInteger index = 0; index < queue.count && index < 2000; index++) {
        AXUIElementRef element = (__bridge AXUIElementRef)queue[index];
        if ([attribute(element, key) isEqual:value] &&
            (!role || [attribute(element, kAXRoleAttribute) isEqual:role])) {
            [result addObject:(__bridge id)element];
            if (firstOnly) break;
        }
        NSArray *children = attribute(element, kAXChildrenAttribute);
        for (id child in children.reverseObjectEnumerator) {
            if (![seen containsObject:child]) {
                [seen addObject:child];
                [queue addObject:child];
            }
        }
    }
    return result;
}

static NSArray *find(AXUIElementRef root, CFStringRef key, NSString *value) {
    return scan(root, key, value, nil, NO);
}

static NSArray *childSheets(AXUIElementRef root) {
    NSMutableArray *result = [NSMutableArray array];
    for (id child in attribute(root, kAXChildrenAttribute)) {
        if ([attribute((__bridge AXUIElementRef)child, kAXRoleAttribute) isEqual:@"AXSheet"])
            [result addObject:child];
    }
    return result;
}

static id first(AXUIElementRef root, CFStringRef key, NSString *value, NSString *role) {
    return scan(root, key, value, role, YES).firstObject;
}

static BOOL press(AXUIElementRef root, CFStringRef key, NSString *value) {
    NSArray *elements = find(root, key, value);
    return elements.count == 1 &&
        AXUIElementPerformAction((__bridge AXUIElementRef)elements.firstObject,
                                 kAXPressAction) == kAXErrorSuccess;
}

static AXUIElementRef application(NSString *identifier) {
    NSRunningApplication *app =
        [NSRunningApplication runningApplicationsWithBundleIdentifier:identifier].firstObject;
    if (!app) return NULL;
    AXUIElementRef root = AXUIElementCreateApplication(app.processIdentifier);
    AXUIElementSetMessagingTimeout(root, 0.2);
    return root;
}

static void openSettings(NSString *pane) {
    NSString *url = [@"x-apple.systempreferences:com.apple.preference.security?"
                     stringByAppendingString:pane];
    [NSWorkspace.sharedWorkspace openURL:[NSURL URLWithString:url]];
}

static void tick(void) {
    [NSRunLoop.currentRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.2]];
}

static void stopRuntime(void) {
    NSURL *ownURL = NSBundle.mainBundle.bundleURL.URLByResolvingSymlinksInPath;
    for (NSRunningApplication *app in [NSRunningApplication
             runningApplicationsWithBundleIdentifier:NSBundle.mainBundle.bundleIdentifier]) {
        if (app.processIdentifier != getpid() &&
            [app.bundleURL.URLByResolvingSymlinksInPath isEqual:ownURL]) {
            [app terminate];
            NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:2];
            while (!app.terminated && deadline.timeIntervalSinceNow > 0) tick();
            if (!app.terminated) [app forceTerminate];
        }
    }
}

static NSString *requestAccessibility(NSString *path, NSDate *deadline) {
    if ([accessibilityProbe()[@"operational"] boolValue]) return @"already_granted";
    AXIsProcessTrustedWithOptions((__bridge CFDictionaryRef)@{
        (__bridge NSString *)kAXTrustedCheckOptionPrompt: @YES
    });
    [NSWorkspace.sharedWorkspace activateFileViewerSelectingURLs:@[NSBundle.mainBundle.bundleURL]];
    openSettings(@"Privacy_Accessibility");
    // The first AX grant must come from the user, not from an untrusted UI driver.
    report(path, @"running", @"approval_requested");
    while (deadline.timeIntervalSinceNow > 0) {
        // The trust preflight can be cached in this process; test a real AX operation.
        if ([accessibilityProbe()[@"operational"] boolValue]) return @"granted";
        tick();
    }
    return @"accessibility_approval_timeout";
}

static void dismissScreenRequest(void) {
    AXUIElementRef root = application(@"com.apple.UserNotificationCenter");
    if (!root) return;
    for (id window in attribute(root, kAXWindowsAttribute)) {
        AXUIElementRef element = (__bridge AXUIElementRef)window;
        NSArray *texts = find(element, kAXRoleAttribute, @"AXStaticText");
        BOOL ours = NO;
        for (id text in texts) {
            NSString *value = attribute((__bridge AXUIElementRef)text, kAXValueAttribute);
            if ([value isKindOfClass:NSString.class] &&
                [value containsString:@"Codex Computer Use"] &&
                ([value localizedCaseInsensitiveContainsString:@"screen"] ||
                 [value localizedCaseInsensitiveContainsString:@"record"])) ours = YES;
        }
        if (ours) press(element, kAXTitleAttribute, @"Open System Settings");
    }
    CFRelease(root);
}

static id screenSection(AXUIElementRef root) {
    NSArray *windows = find(root, kAXIdentifierAttribute, @"main");
    if (windows.count != 1) return nil;
    NSString *title = attribute((__bridge AXUIElementRef)windows.firstObject, kAXTitleAttribute);
    for (id area in find(root, kAXRoleAttribute, @"AXScrollArea")) {
        BOOL heading = NO;
        for (id child in attribute((__bridge AXUIElementRef)area, kAXChildrenAttribute)) {
            AXUIElementRef element = (__bridge AXUIElementRef)child;
            if ([attribute(element, kAXRoleAttribute) isEqual:@"AXStaticText"])
                heading = heading || [attribute(element, kAXValueAttribute) isEqual:title];
            else if (heading && [attribute(element, kAXRoleAttribute) isEqual:@"AXGroup"])
                return child;
        }
    }
    return nil;
}

static void key(CGKeyCode code, CGEventFlags flags) {
    for (int down = 1; down >= 0; down--) {
        CGEventRef event = CGEventCreateKeyboardEvent(NULL, code, down);
        CGEventSetFlags(event, flags);
        CGEventPost(kCGHIDEventTap, event);
        CFRelease(event);
    }
}

static void typePath(NSString *path) {
    key(0, kCGEventFlagMaskCommand);
    UniChar *characters = malloc(path.length * sizeof(UniChar));
    [path getCharacters:characters range:NSMakeRange(0, path.length)];
    for (NSUInteger offset = 0; offset < path.length;) {
        NSUInteger length = MIN(16, path.length - offset);
        if (length > 1 && offset + length < path.length &&
            CFStringIsSurrogateHighCharacter(characters[offset + length - 1])) length--;
        for (int down = 1; down >= 0; down--) {
            CGEventRef event = CGEventCreateKeyboardEvent(NULL, 0, down);
            CGEventSetFlags(event, 0);
            CGEventKeyboardSetUnicodeString(event, length, characters + offset);
            CGEventPost(kCGHIDEventTap, event);
            CFRelease(event);
        }
        offset += length;
    }
    free(characters);
}

static BOOL selectFile(AXUIElementRef panel, AXUIElementRef element) {
    id position = attribute(element, kAXPositionAttribute);
    id size = attribute(element, kAXSizeAttribute);
    CGPoint point;
    CGSize dimensions;
    if (!position || !size ||
        !AXValueGetValue((__bridge AXValueRef)position, kAXValueCGPointType, &point) ||
        !AXValueGetValue((__bridge AXValueRef)size, kAXValueCGSizeType, &dimensions)) return NO;
    point.x += dimensions.width / 2;
    point.y += dimensions.height / 2;
    id windowPosition = attribute(panel, kAXPositionAttribute);
    id windowSize = attribute(panel, kAXSizeAttribute);
    CGPoint origin;
    CGSize bounds;
    if (!windowPosition || !windowSize ||
        !AXValueGetValue((__bridge AXValueRef)windowPosition, kAXValueCGPointType, &origin) ||
        !AXValueGetValue((__bridge AXValueRef)windowSize, kAXValueCGSizeType, &bounds)) return NO;
    if (!CGRectContainsPoint((CGRect){origin, bounds}, point)) {
        // Go to Folder can leave the final NSBrowser column offscreen.
        key(124, 0);
        tick();
        return NO;
    }
    for (int down = 1; down >= 0; down--) {
        CGEventRef event = CGEventCreateMouseEvent(NULL,
            down ? kCGEventLeftMouseDown : kCGEventLeftMouseUp, point, kCGMouseButtonLeft);
        CGEventSetFlags(event, 0);
        CGEventSetIntegerValueField(event, kCGMouseEventClickState, 1);
        CGEventPost(kCGHIDEventTap, event);
        CFRelease(event);
    }
    return YES;
}

static BOOL addScreenApp(AXUIElementRef root, AXUIElementRef section, NSDate *deadline) {
    if (!press(section, kAXDescriptionAttribute, @"Add")) return NO;
    id panel = nil;
    while (!panel && deadline.timeIntervalSinceNow > 0) {
        for (id window in attribute(root, kAXWindowsAttribute)) {
            if ([attribute((__bridge AXUIElementRef)window, kAXTitleAttribute) isEqual:@"Open"])
                panel = window;
        }
        tick();
    }
    if (!panel) return NO;
    BOOL entered = NO;
    BOOL confirmed = NO;
    NSDate *closedSince = nil;
    NSDate *lastShortcut = NSDate.distantPast;
    while (deadline.timeIntervalSinceNow > 0) {
        id currentPanel = nil;
        id liveRoot = CFBridgingRelease(application(@"com.apple.systempreferences"));
        for (id window in attribute((__bridge AXUIElementRef)liveRoot, kAXWindowsAttribute)) {
            if ([attribute((__bridge AXUIElementRef)window, kAXIdentifierAttribute)
                 isEqual:@"open-panel"]) currentPanel = window;
        }
        if (!currentPanel) {
            if (confirmed) {
                if (closedSince && -closedSince.timeIntervalSinceNow > 1) return YES;
                if (!closedSince) closedSince = NSDate.date;
            }
            tick();
            continue;
        }
        closedSince = nil;
        panel = currentPanel;
        NSArray *sheets = childSheets((__bridge AXUIElementRef)panel);
        if (!entered && sheets.count == 0 && -lastShortcut.timeIntervalSinceNow > 1) {
            NSRunningApplication *settings = [NSRunningApplication
                runningApplicationsWithBundleIdentifier:@"com.apple.systempreferences"].firstObject;
            [settings activateWithOptions:0];
            AXUIElementPerformAction((__bridge AXUIElementRef)panel, kAXRaiseAction);
            tick();
            key(5, kCGEventFlagMaskCommand | kCGEventFlagMaskShift); // Go to Folder
            lastShortcut = NSDate.date;
        }
        if (!entered && sheets.count == 1) {
            NSArray *fields = find((__bridge AXUIElementRef)sheets.firstObject,
                                   kAXRoleAttribute, @"AXTextField");
            if (fields.count == 1) {
                AXUIElementSetAttributeValue((__bridge AXUIElementRef)fields.firstObject,
                                              kAXFocusedAttribute, kCFBooleanTrue);
                typePath(NSBundle.mainBundle.bundlePath);
                NSDate *settled = [NSDate dateWithTimeIntervalSinceNow:0.5];
                while (settled.timeIntervalSinceNow > 0) tick();
                NSString *actual = attribute((__bridge AXUIElementRef)fields.firstObject, kAXValueAttribute);
                if (![actual.stringByStandardizingPath isEqual:
                      NSBundle.mainBundle.bundlePath.stringByStandardizingPath]) continue;
                key(36, 0); // Accept the exact installed path.
                entered = YES;
            }
        } else if (entered && sheets.count == 0) {
            id button = attribute((__bridge AXUIElementRef)panel, kAXDefaultButtonAttribute);
            if (!button) button = first((__bridge AXUIElementRef)panel,
                                         kAXTitleAttribute, @"Open", @"AXButton");
            id candidate = first((__bridge AXUIElementRef)panel, kAXValueAttribute,
                                 NSBundle.mainBundle.bundleURL.lastPathComponent, @"AXTextField");
            if (candidate) {
                AXUIElementRef name = (__bridge AXUIElementRef)candidate;
                if (![attribute(name, kAXSelectedAttribute) boolValue]) {
                    selectFile((__bridge AXUIElementRef)panel, name);
                } else if (button &&
                    [attribute((__bridge AXUIElementRef)button, kAXEnabledAttribute) boolValue]) {
                    confirmed = AXUIElementPerformAction((__bridge AXUIElementRef)button,
                                                          kAXPressAction) == kAXErrorSuccess;
                }
            }
        }
        tick();
    }
    return NO;
}

static NSString *requestScreen(NSDate *deadline) {
    if (CGPreflightScreenCaptureAccess()) return @"already_granted";
    if (!AXIsProcessTrusted()) return @"accessibility_required";
    // The request runs in the service process so TCC records its final code identity.
    CGRequestScreenCaptureAccess();
    openSettings(@"Privacy_ScreenCapture");
    NSString *identifier = [NSBundle.mainBundle.bundleURL.lastPathComponent
                            stringByAppendingString:@"_Toggle"];
    BOOL pressed = NO;
    BOOL resetStale = NO;
    BOOL added = NO;
    NSDate *changed = nil;
    while (deadline.timeIntervalSinceNow > 0) {
        dismissScreenRequest();
        AXUIElementRef root = application(@"com.apple.systempreferences");
        if (root) {
            id section = screenSection(root);
            NSArray *toggles = section ?
                find((__bridge AXUIElementRef)section, kAXIdentifierAttribute, identifier) : @[];
            if (section && toggles.count == 0 && !added) {
                added = addScreenApp(root, (__bridge AXUIElementRef)section, deadline);
                if (added) {
                    pressed = YES;
                    changed = NSDate.date;
                }
            }
            if (toggles.count > 1) {
                CFRelease(root);
                return @"ambiguous_screen_recording_rows";
            }
            if (toggles.count == 1) {
                AXUIElementRef toggle = (__bridge AXUIElementRef)toggles.firstObject;
                NSNumber *enabled = attribute(toggle, kAXValueAttribute);
                if (!pressed && [enabled isKindOfClass:NSNumber.class]) {
                    // An enabled row with a failed fresh preflight can retain an old ad-hoc hash.
                    if (!enabled.boolValue || !resetStale) {
                        if (AXUIElementPerformAction(toggle, kAXPressAction) == kAXErrorSuccess) {
                            if (enabled.boolValue) resetStale = YES;
                            else {
                                pressed = YES;
                                changed = NSDate.date;
                            }
                        }
                    }
                }
                if (pressed && enabled.boolValue &&
                    -changed.timeIntervalSinceNow > 1) {
                    // Do not click Quit & Reopen: it would kill this reporting process.
                    if (press(root, kAXTitleAttribute, @"Later")) {
                        CFRelease(root);
                        return @"restart_required";
                    }
                    NSArray *sheets = find(root, kAXRoleAttribute, @"AXSheet");
                    if (sheets.count == 0) {
                        CFRelease(root);
                        return @"restart_required";
                    }
                }
            }
            CFRelease(root);
        }
        if (CGPreflightScreenCaptureAccess()) return @"granted";
        tick();
    }
    return @"screen_recording_approval_pending";
}

static int permissionMain(int argc, const char **argv) {
    const char *modeValue = getenv("CUA_PERMISSION_MODE");
    const char *reportValue = getenv("CUA_PERMISSION_REPORT");
    if (!modeValue || !reportValue) return NSApplicationMain(argc, argv);
    @autoreleasepool {
        if (![NSBundle.mainBundle.bundleIdentifier isEqual:@"com.openai.sky.CUAService"])
            return NSApplicationMain(argc, argv);
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyAccessory];
        // The supplied main already installed its delegate; skip its service launch handlers.
        [NSApp setDelegate:nil];
        NSString *mode = [NSString stringWithUTF8String:modeValue];
        NSString *path = [NSString stringWithUTF8String:reportValue];
        const char *timeout = getenv("CUA_PERMISSION_TIMEOUT");
        double seconds = timeout ? atof(timeout) : 300;
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 300 * NSEC_PER_MSEC),
                       dispatch_get_main_queue(), ^{
            NSDate *deadline = [NSDate dateWithTimeIntervalSinceNow:seconds];
            report(path, @"running", mode);
            NSString *detail = @"checked";
            if ([mode isEqual:@"stop"]) stopRuntime();
            else if ([mode isEqual:@"accessibility"]) detail = requestAccessibility(path, deadline);
            else if ([mode isEqual:@"screen"]) detail = requestScreen(deadline);
            else if ([mode isEqual:@"post"]) {
                if (!CGPreflightPostEventAccess()) CGRequestPostEventAccess();
                detail = @"restart_required";
            } else if (![mode isEqual:@"status"]) detail = @"unknown_mode";
            report(path, @"complete", detail);
            exit(0);
        });
        [NSApp run];
        return 0;
    }
}

extern int32_t swiftApplicationMain(int32_t argc, const char **argv)
    __asm__("_$s6AppKit17NSApplicationMainys5Int32VAD_SpySpys4Int8VGSgGtF")
    __attribute__((swiftcall));

static int32_t __attribute__((swiftcall)) permissionSwiftMain(int32_t argc, const char **argv) {
    return permissionMain(argc, argv);
}

__attribute__((constructor))
static void starting(void) {
    const char *path = getenv("CUA_PERMISSION_REPORT");
    if (path && getenv("CUA_PERMISSION_MODE")) {
        NSData *data = [NSJSONSerialization dataWithJSONObject:@{
            @"state": @"starting", @"pid": @(getpid())
        } options:0 error:nil];
        [data writeToFile:[NSString stringWithUTF8String:path]
                 options:NSDataWritingAtomic error:nil];
    }
}

// Replace AppKit entry while retaining the signed executable's permission identity.
__attribute__((used, section("__DATA,__interpose")))
static const struct {
    const void *replacement;
    const void *original;
} applicationMain[] = {
    { (const void *)permissionMain, (const void *)NSApplicationMain },
    { (const void *)permissionSwiftMain, (const void *)swiftApplicationMain }
};
