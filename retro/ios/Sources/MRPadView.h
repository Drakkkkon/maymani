#import <UIKit/UIKit.h>

// Экранные кнопки поверх игры. Для каждой консоли свой набор (layout из каталога).
@interface MRPadView : UIView
@property (nonatomic, copy) NSString *layout;       // ab, snes, gba, md, psx, arc, single
@property (nonatomic, assign) CGRect padArea;       // где рисовать кнопки (в портрете — под картинкой)
@property (nonatomic, assign) float opacity;
@end
