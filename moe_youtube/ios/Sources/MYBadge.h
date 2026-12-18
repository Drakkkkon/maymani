#import <UIKit/UIKit.h>

// Число новых видео в подписках: значок на иконке приложения и на вкладке.
// iPad 1 (iOS 5) не умеет push-уведомлений для такого приложения, поэтому значок обновляется,
// пока приложение открыто (раз в несколько минут и при каждом входе в него).
@interface MYBadge : NSObject
+ (void)setTabItem:(UITabBarItem *)item;
+ (void)refresh;
+ (void)setCount:(NSInteger)n;
@end
