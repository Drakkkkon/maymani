#import "MRKeyView.h"
#import "MREmu.h"

@implementation MRKeyView {
    UIView *_empty;
}
@synthesize onChange = _onChange, forwardToEmulator = _forwardToEmulator, mask = _mask;
- (id)initWithFrame:(CGRect)f { self = [super initWithFrame:f]; if (self) _forwardToEmulator = YES; return self; }
- (BOOL)canBecomeFirstResponder { return YES; }
- (BOOL)hasText { return NO; }
- (void)deleteBackward {}
- (UIView *)inputView { if (!_empty) _empty = [[UIView alloc] initWithFrame:CGRectZero]; return _empty; }
- (UITextAutocorrectionType)autocorrectionType { return UITextAutocorrectionTypeNo; }
- (UITextAutocapitalizationType)autocapitalizationType { return UITextAutocapitalizationTypeNone; }
- (void)insertText:(NSString *)text {
    // iCade: на каждое действие пара символов — «нажато» и «отпущено»
    static const char *dn = "wdxayuiohjkl";
    static const char *up = "eczqtfmgrnpv";
    // вверх, вправо, вниз, влево, затем кнопки 1…8 → B, A, Y, X, L, R, Select, Start
    static const int bit[12] = { 4, 7, 5, 6, 0, 8, 1, 9, 10, 11, 2, 3 };
    for (NSUInteger i = 0; i < text.length; i++) {
        unichar u = [text characterAtIndex:i];
        if (u > 127 || u == 0) continue;
        const char *p = strchr(dn, (char)u);
        if (p) { _mask |= 1u << bit[p - dn]; continue; }
        p = strchr(up, (char)u);
        if (p) _mask &= ~(1u << bit[p - up]);
    }
    if (_forwardToEmulator) [[MREmu shared] setCadeMask:_mask];
    if (_onChange) _onChange(_mask, text);
}
@end
