#import <AppKit/AppKit.h>
#import <objc/runtime.h>
#include <dlfcn.h>
#include <math.h>
#import "../scripts/macos/popover.m"

void *TexoStatusItemButton(void) { return NULL; }
int TexoGetCopyFormat(void) { return 2; }
void TexoSetCopyFormat(int format) { }
int TexoGetRecognitionMode(void) { return 1; }
void TexoSetRecognitionMode(int mode) { }

@interface ClipboardSpyView : TexoResultView
@property int copies;
@property int cuts;
@property int pastes;
@end
@implementation ClipboardSpyView
- (void)copy:(id)sender { self.copies++; }
- (void)cut:(id)sender { self.cuts++; }
- (void)paste:(id)sender { self.pastes++; }
@end

static int failures;
static int selectedAction;
static NSPasteboard *cutPasteboard;
static void recordAction(int action) { selectedAction = action; }
static id privateCutPasteboard(id object, SEL selector) { return cutPasteboard; }
static void check(BOOL condition, const char *message) {
    fprintf(condition ? stdout : stderr, "%s %s\n", condition ? "PASS" : "FAIL", message);
    if (!condition) failures++;
}
static NSEvent *key(NSString *character, NSEventModifierFlags modifiers, NSWindow *window) {
    return [NSEvent keyEventWithType:NSEventTypeKeyDown location:NSZeroPoint modifierFlags:modifiers
                         timestamp:0 windowNumber:window.windowNumber context:nil characters:character
       charactersIgnoringModifiers:character isARepeat:NO keyCode:0];
}
static void finishUndoGroup(NSTextView *view) {
    [view breakUndoCoalescing];
    [NSRunLoop.mainRunLoop runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.01]];
}

int main(void) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
        popoverController = [[TexoPopoverController alloc] init];
        NSWindow *window = [[NSWindow alloc] initWithContentRect:NSMakeRect(-10000, -10000, 760, 430)
                                                    styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
        window.releasedWhenClosed = NO;
        window.contentView = popoverController.view;
        TexoResultView *view = popoverController.result;
        [window makeFirstResponder:view];
        TexoPopoverSetResult("abc");
        NSFont *font = [view.textStorage attribute:NSFontAttributeName atIndex:0 effectiveRange:NULL];
        check(font && fabs(font.pointSize - 15) < 0.01 && (font.fontDescriptor.symbolicTraits & NSFontMonoSpaceTrait), "programmatic result preserves editor font");
        [view setSelectedRange:NSMakeRange(1, 0)];
        BOOL handled = [view performKeyEquivalent:key(@"a", NSEventModifierFlagCommand, window)];
        check(handled && NSEqualRanges(view.selectedRange, NSMakeRange(0, 3)), "focused Command-A selects all");
        check(view.allowsUndo, "text editing opts into undo");
        [view.undoManager removeAllActions];
        [view setSelectedRange:NSMakeRange(view.string.length, 0)];
        [view insertText:@"d" replacementRange:NSMakeRange(NSNotFound, 0)];
        finishUndoGroup(view);
        [view performKeyEquivalent:key(@"z", NSEventModifierFlagCommand, window)];
        check([view.string isEqualToString:@"abc"], "focused Command-Z undoes typing");
        [view performKeyEquivalent:key(@"z", NSEventModifierFlagCommand | NSEventModifierFlagShift, window)];
        check([view.string isEqualToString:@"abcd"], "focused Command-Shift-Z redoes typing");

        [view.undoManager removeAllActions];
        TexoPopoverSetResult("$$abcd$$");
        finishUndoGroup(view);
        [view performKeyEquivalent:key(@"z", NSEventModifierFlagCommand, window)];
        check([view.string isEqualToString:@"abcd"], "format replacement preserves edits and is undoable");
        void (*resetUndo)(void) = dlsym(RTLD_DEFAULT, "TexoPopoverResetUndo");
        check(resetUndo != NULL, "new OCR result can reset undo history");
        if (resetUndo) {
            TexoPopoverSetBusy(true);
            TexoPopoverSetResult("new OCR");
            resetUndo();
            TexoPopoverSetBusy(false);
            check([view.string isEqualToString:@"new OCR"] && !view.undoManager.canUndo, "new OCR baseline replaces text while busy and clears undo");
        }
        NSButton *pptButton = nil;
        NSUInteger formulaButtons = 0, pptButtons = 0;
        for (NSView *subview in popoverController.view.subviews) {
            if ([subview isKindOfClass:NSButton.class]) {
                if (subview.tag == 7) formulaButtons++;
                if (subview.tag == 9) { pptButtons++; pptButton = (NSButton *)subview; }
            }
        }
        check(formulaButtons == 1 && pptButtons == 1 && popoverController.resultCopyButton.enabled && pptButton.enabled,
              "formula and PPT each have one enabled copy button");
        check([popoverController.resultCopyButton.title isEqualToString:@"复制公式"] &&
              [popoverController.resultCopyButton.accessibilityLabel isEqualToString:@"复制公式"] &&
              [popoverController.resultCopyButton.toolTip containsString:@"编辑"], "formula copy has a fixed caption and describes the current edited result");
        check([pptButton.title isEqualToString:@"复制到 PPT"] &&
              [pptButton.accessibilityLabel isEqualToString:@"复制到 PPT"] &&
              [pptButton.toolTip containsString:@"编辑"], "PPT copy has a fixed caption and describes the current edited result");
        TexoPopoverSetResult("edited formula");
        popoverController.callback = recordAction;
        [popoverController.resultCopyButton performClick:nil];
        check(selectedAction == 7 && strcmp(TexoPopoverGetResult(), "edited formula") == 0, "formula button dispatches the current edited result");
        [pptButton performClick:nil];
        check(selectedAction == 9 && strcmp(TexoPopoverGetResult(), "edited formula") == 0, "PPT button dispatches the current edited result");
        TexoPopoverSetBusy(true);
        check(!popoverController.resultCopyButton.enabled && !pptButton.enabled, "both copy buttons are disabled while busy");
        TexoPopoverSetBusy(false);
        TexoPopoverSetResult("");
        check(!popoverController.resultCopyButton.enabled && !pptButton.enabled, "both copy buttons are disabled for an empty result");
        TexoPopoverSetStatus("full diagnostic error");
        check([popoverController.status.stringValue isEqualToString:@"full diagnostic error"] &&
              [popoverController.status.toolTip isEqualToString:@"full diagnostic error"], "status tooltip preserves the complete diagnostic message");
        TexoPopoverSetCaptureShortcut("⌃⌥K");
        check([popoverController.inputButtons[1].title isEqualToString:@"截图 ⌃⌥K"] &&
              [popoverController.inputButtons[1].accessibilityLabel isEqualToString:@"截图 ⌃⌥K"], "capture button and accessibility reflect the configured shortcut");

        NSPasteboard *board = [NSPasteboard pasteboardWithUniqueName];
        [board clearContents];
        NSString *sourceType = @"com.chricheng.texo.source";
        NSString *source = @"参数 $w_0 = \\frac{m}{n}$\n第二行 $m=2$ 😀";
        NSString *html = @"<p>参数 <math xmlns=\"http://www.w3.org/1998/Math/MathML\"><semantics><msub><mi>w</mi><mn>0</mn></msub><annotation encoding=\"application/x-tex\">w_0</annotation></semantics></math></p>";
        NSPasteboardItem *officeItem = [[NSPasteboardItem alloc] init];
        [officeItem setString:html forType:NSPasteboardTypeHTML];
        [officeItem setString:source forType:sourceType];
        check([board writeObjects:@[officeItem]], "Office paste fixture uses only a private pasteboard");
        NSPasteboardType preferred = [view preferredPasteboardTypeFromArray:board.types restrictedToTypesFromArray:nil];
        check([preferred isEqualToString:sourceType], "Texo prefers its editor source over flattened MathML HTML");
        TexoPopoverSetResult("before paste");
        TexoPopoverResetUndo();
        [view setSelectedRange:NSMakeRange(0, view.string.length)];
        BOOL pasted = [view readSelectionFromPasteboard:board type:preferred];
        check(pasted && [view.string isEqualToString:source], "Office round trip restores exact Markdown, formulas and Unicode");
        finishUndoGroup(view);
        check(view.undoManager.canUndo, "Office source paste participates in editor undo");
        if (view.undoManager.canUndo) [view.undoManager undo];
        check([view.string isEqualToString:@"before paste"], "undo restores the selection replaced by Office source paste");
        TexoPopoverSetBusy(true);
        check(![view readSelectionFromPasteboard:board type:sourceType] && [view.string isEqualToString:@"before paste"],
              "busy editor rejects Office source paste");
        TexoPopoverSetBusy(false);
        [board clearContents];
        [board setString:@"普通文本 $y$" forType:NSPasteboardTypeString];
        preferred = [view preferredPasteboardTypeFromArray:board.types restrictedToTypesFromArray:nil];
        [view setSelectedRange:NSMakeRange(0, view.string.length)];
        check([view readSelectionFromPasteboard:board type:preferred] && [view.string isEqualToString:@"普通文本 $y$"],
              "ordinary paste keeps the native text import path");
        [board releaseGlobally];

        const char *(*getCopiedSelection)(void) = dlsym(RTLD_DEFAULT, "TexoPopoverGetCopiedSelection");
        check(getCopiedSelection != NULL, "native editor exposes source captured by the copy gesture");
        NSString *selectionText = @"选中 😀 $x$";
        TexoPopoverSetResult("前文 选中 😀 $x$ 后文");
        NSRange selectionRange = [view.string rangeOfString:selectionText];
        [view setSelectedRange:selectionRange];
        if (getCopiedSelection) check(strcmp(getCopiedSelection(), "") == 0, "copied-selection getter is empty before a copy gesture");
        BOOL copyOverridden = class_getMethodImplementation(TexoResultView.class, @selector(copy:)) !=
                              class_getMethodImplementation(NSTextView.class, @selector(copy:));
        check(copyOverridden, "editor copy dispatches the saved copy mode instead of native plain clipboard writes");
        if (copyOverridden) {
            popoverController.callback = recordAction;
            NSString *beforeCopy = view.string;
            selectedAction = 0;
            [view performKeyEquivalent:key(@"c", NSEventModifierFlagCommand, window)];
            check(selectedAction == 43 && [view.string isEqualToString:beforeCopy] && NSEqualRanges(view.selectedRange, selectionRange),
                  "Command-C dispatches selection copy without modifying text or selection");
            [view setSelectedRange:NSMakeRange(0, 0)];
            if (getCopiedSelection) check([[NSString stringWithUTF8String:getCopiedSelection()] isEqualToString:selectionText],
                                         "copy snapshot keeps exact Unicode after the live selection changes");
            [view setSelectedRange:selectionRange];
            selectedAction = 0;
            [view copy:nil];
            check(selectedAction == 43, "context-menu copy dispatches the same selection action");
            selectedAction = 0;
            [view setSelectedRange:NSMakeRange(selectionRange.location, 0)];
            [view copy:nil];
            check(selectedAction == 0, "copy without a selection does not dispatch an operation");
        }

        // Redirect this test process's native copy accessor before testing cut.
        // The real general pasteboard is never obtained or modified.
        cutPasteboard = [NSPasteboard pasteboardWithUniqueName];
        Method generalAccessor = class_getClassMethod(NSPasteboard.class, @selector(generalPasteboard));
        IMP originalAccessor = method_setImplementation(generalAccessor, (IMP)privateCutPasteboard);
        @try {
            TexoPopoverSetResult("before selected after");
            TexoPopoverResetUndo();
            [view setSelectedRange:[view.string rangeOfString:@"selected"]];
            selectedAction = 0;
            [view cut:nil];
            check([[cutPasteboard stringForType:NSPasteboardTypeString] isEqualToString:@"selected"],
                  "cut synchronously copies its source to the redirected private pasteboard");
            check(selectedAction == 0 && [view.string isEqualToString:@"before  after"],
                  "cut deletes after synchronous plain copy without dispatching an asynchronous copy");
            finishUndoGroup(view);
            if (view.undoManager.canUndo) [view.undoManager undo];
            check([view.string isEqualToString:@"before selected after"], "cut deletion remains undoable");
        } @finally {
            method_setImplementation(generalAccessor, originalAccessor);
            [cutPasteboard releaseGlobally];
            cutPasteboard = nil;
        }

        ClipboardSpyView *spy = [[ClipboardSpyView alloc] initWithFrame:NSMakeRect(0, 0, 100, 50)];
        [window.contentView addSubview:spy];
        [window makeFirstResponder:spy];
        for (NSString *character in @[@"c", @"x", @"v"]) {
            [spy performKeyEquivalent:key(character, NSEventModifierFlagCommand, window)];
        }
        check(spy.copies == 1 && spy.cuts == 1 && spy.pastes == 1, "focused standard clipboard commands dispatch to text view");
        [window makeFirstResponder:view];
        for (NSString *character in @[@"a", @"c", @"x", @"v", @"z"]) {
            [spy performKeyEquivalent:key(character, NSEventModifierFlagCommand, window)];
        }
        check(spy.copies == 1 && spy.cuts == 1 && spy.pastes == 1, "unfocused editor leaves commands untouched");
        [window close];
        popoverController = nil;
    }
    return failures ? 1 : 0;
}
