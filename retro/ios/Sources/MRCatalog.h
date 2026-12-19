#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>

// Каталог консолей и ядер, папки данных, настройки.
@interface MRCatalog : NSObject
+ (NSArray *)consoles;                       // NSDictionary: key, folder, name, letter, color, layout, ext
+ (NSDictionary *)consoleForKey:(NSString *)key;
+ (NSArray *)coresForConsole:(NSString *)key; // NSDictionary: id, console, note, rec, bytes, user(BOOL)
+ (NSDictionary *)coreForId:(NSString *)cid;
+ (NSString *)selectedCoreIdForConsole:(NSString *)key;
+ (void)selectCore:(NSString *)cid forConsole:(NSString *)key;
+ (NSString *)pathForCore:(NSString *)cid;
+ (int)installedCoreCount;
+ (long long)installedCoreBytes;
+ (void)rescanUserCores;                      // Documents/cores/*.dylib

+ (NSString *)documents;
+ (NSString *)romsDir;
+ (NSString *)savesDir;
+ (NSString *)statesDir;
+ (NSString *)systemDir;
+ (void)prepareFolders;

+ (UIColor *)colorFromHex:(NSString *)hex;
+ (NSString *)version;
@end

// Простые настройки.
BOOL MRPref(NSString *key, BOOL def);
void MRSetPref(NSString *key, BOOL v);
float MRPrefF(NSString *key, float def);
void MRSetPrefF(NSString *key, float v);
