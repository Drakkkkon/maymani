#import <Foundation/Foundation.h>

// Игры: сканирование папок ROMs/<консоль>, недавние и избранное.
// Игра — NSDictionary: path, name, console (ключ консоли).
@interface MRLibrary : NSObject
+ (NSArray *)gamesForConsole:(NSString *)key;   // key == nil — все консоли
+ (int)countForConsole:(NSString *)key;
+ (NSArray *)recentGames;
+ (NSArray *)favoriteGames;
+ (void)addRecent:(NSDictionary *)game;
+ (BOOL)isFavorite:(NSDictionary *)game;
+ (void)setFavorite:(BOOL)f game:(NSDictionary *)game;
+ (void)invalidate;
+ (NSString *)diagnosticText;   // для экрана «Что видит программа»
@end
