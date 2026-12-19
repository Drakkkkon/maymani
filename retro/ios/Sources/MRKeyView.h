#import <UIKit/UIKit.h>

// Приём команд iCade / Bluetooth-клавиатуры. На iOS 5 клавиатура даёт только нажатия символов,
// поэтому геймпад в режиме iCade приходит как пары символов «нажато»/«отпущено».
@interface MRKeyView : UIView <UIKeyInput>
@property (nonatomic, copy) void (^onChange)(unsigned mask, NSString *chars);
@property (nonatomic, assign) BOOL forwardToEmulator;   // YES — отдавать кнопки эмулятору (по умолчанию)
@property (nonatomic, readonly) unsigned mask;
@end
