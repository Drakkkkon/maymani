#import <UIKit/UIKit.h>

// Маленький веб-сервер: компьютер открывает страницу в браузере и загружает игры и BIOS по Wi-Fi.
@interface MRWifiServer : NSObject
+ (MRWifiServer *)shared;
@property (nonatomic, readonly) BOOL running;
- (BOOL)start;                 // порт 8080
- (void)stop;
- (NSString *)address;         // http://192.168.x.x:8080 или nil
@end

@interface MRWifiController : UIViewController
@end
