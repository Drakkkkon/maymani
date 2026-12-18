#import <Foundation/Foundation.h>

extern NSString *const MYDownloadsChanged;

// Скачивание видео и звука на сам iPad (в папку Documents) с докачкой после обрыва.
// Состояния записи: queued → preparing (сервер готовит файл целиком) → downloading → done / error.
@interface MYDownloads : NSObject
+ (MYDownloads *)shared;
- (NSArray *)items;                                              // NSMutableDictionary
- (void)addItem:(NSDictionary *)videoItem audioOnly:(BOOL)audio;
- (void)retry:(NSDictionary *)item;
- (void)remove:(NSDictionary *)item;
- (NSString *)localPathForItem:(NSDictionary *)item;             // nil, если файла нет
- (unsigned long long)totalBytes;
- (void)resumePending;
@end
