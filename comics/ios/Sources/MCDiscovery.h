#import <Foundation/Foundation.h>

// Автопоиск сервера «Мое_ютуб» в локальной сети: широковещательный UDP-запрос,
// сервер отвечает своим портом, адрес берётся из ответа.
@interface MCDiscovery : NSObject
+ (void)discoverWithTimeout:(NSTimeInterval)timeout
                 completion:(void (^)(NSString *hostPort, NSString *serverName))cb;   // hostPort == nil — не нашли
@end
