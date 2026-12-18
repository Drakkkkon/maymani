#import <Foundation/Foundation.h>

// Локальные данные приложения: недавние, места остановки, настройки воспроизведения.
@interface MYStore : NSObject
+ (NSDictionary *)cleanItem:(NSDictionary *)item;      // только строки и числа — годится для NSUserDefaults
+ (NSArray *)recent;
+ (void)rememberItem:(NSDictionary *)item;
+ (void)clearRecent;
+ (double)positionForId:(NSString *)vid;               // 0, если нет сохранённого места
+ (void)savePosition:(double)pos duration:(double)dur forId:(NSString *)vid;
+ (void)clearPositionForId:(NSString *)vid;
+ (float)speed;                                        // 0.75 / 1 / 1.25 / 1.5
+ (void)setSpeed:(float)s;
+ (NSInteger)sleepMinutes;                             // 0 = выключен
+ (void)setSleepMinutes:(NSInteger)m;
+ (NSString *)lastVersionSeen;
+ (void)setLastVersionSeen:(NSString *)v;
@end
