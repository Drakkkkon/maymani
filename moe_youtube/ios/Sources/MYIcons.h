#import <UIKit/UIKit.h>

// Простые значки для нижней панели (рисуются кодом, чтобы не возить картинки).
@interface MYIcons : NSObject
+ (UIImage *)search;
+ (UIImage *)subscriptions;
+ (UIImage *)later;
+ (UIImage *)downloads;
+ (UIImage *)settings;
@end
