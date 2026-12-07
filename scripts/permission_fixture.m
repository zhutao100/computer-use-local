#import <AppKit/AppKit.h>
#import <unistd.h>

@interface ReadinessTarget : NSObject <NSApplicationDelegate, NSTextViewDelegate>
@property NSWindow *window;
@property NSTextView *text;
@property NSString *resultPath;
@end

@implementation ReadinessTarget
- (void)writeResult {
    NSData *data = [NSJSONSerialization dataWithJSONObject:@{
        @"pid": @(getpid()), @"text": self.text.string
    } options:0 error:nil];
    [data writeToFile:self.resultPath options:NSDataWritingAtomic error:nil];
}
- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    self.window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, 480, 180)
        styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
    self.window.title = @"Computer Use Readiness Test";
    self.text = [[NSTextView alloc] initWithFrame:self.window.contentView.bounds];
    self.text.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable;
    self.text.richText = NO;
    self.text.automaticQuoteSubstitutionEnabled = NO;
    self.text.automaticDashSubstitutionEnabled = NO;
    self.text.automaticTextReplacementEnabled = NO;
    self.text.delegate = self;
    [self.window.contentView addSubview:self.text];
    [self.window center];
    [self.window makeKeyAndOrderFront:nil];
    [self.window makeFirstResponder:self.text];
    [NSApp activateIgnoringOtherApps:YES];
    [self writeResult];
}
- (void)textDidChange:(NSNotification *)notification {
    [self writeResult];
}
@end

int main(int argc, char **argv) {
    @autoreleasepool {
        if (argc != 2) return 2;
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        ReadinessTarget *delegate = [ReadinessTarget new];
        delegate.resultPath = [NSString stringWithUTF8String:argv[1]];
        NSApp.delegate = delegate;
        [NSApp run];
    }
    return 0;
}
