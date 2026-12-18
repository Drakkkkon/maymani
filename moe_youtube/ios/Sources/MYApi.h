#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>

#import "MYVersion.h"

typedef void (^MYApiCompletion)(NSDictionary *json, NSString *errorText);

// Работа с сервером «Мое_ютуб» на ПК и сохранённые настройки.
@interface MYApi : NSObject
+ (NSString *)serverAddress;
+ (void)setServerAddress:(NSString *)address;
+ (NSString *)baseURLString;          // http://host:port (или пустая строка)
+ (NSInteger)quality;                 // 360 / 480 / 720
+ (void)setQuality:(NSInteger)q;
+ (NSURL *)URLForPath:(NSString *)path;
+ (NSString *)urlEncode:(NSString *)s;
+ (void)getPath:(NSString *)path timeout:(NSTimeInterval)t completion:(MYApiCompletion)cb;
+ (void)loadImagePath:(NSString *)path completion:(void (^)(UIImage *img))cb;
+ (NSString *)formatBytes:(unsigned long long)b;       // "12,3 МБ"
+ (NSString *)durationString:(NSInteger)seconds;       // "1:02:03"
+ (NSString *)agoString:(NSInteger)seconds;            // "3 ч назад"
@end
