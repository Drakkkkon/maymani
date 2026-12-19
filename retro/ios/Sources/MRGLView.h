#import <UIKit/UIKit.h>

// Показывает кадры ядра через OpenGL ES 1.1 (текстура RGB565, пропорции сохраняются).
@interface MRGLView : UIView
@property (nonatomic, assign) BOOL smooth;
- (void)startDisplay;
- (void)stopDisplay;
@end
