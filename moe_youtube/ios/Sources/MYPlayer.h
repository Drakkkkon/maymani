#import <Foundation/Foundation.h>

// Запуск видео: ждёт, пока сервер подготовит ролик, показывает окошко с ходом работы,
// затем включает штатный плеер iPad. Помнит место остановки, применяет скорость и таймер сна.
@interface MYPlayer : NSObject
+ (MYPlayer *)shared;
- (void)playItem:(NSDictionary *)item audioOnly:(BOOL)audio;                 // через сервер
- (void)playLocalPath:(NSString *)path item:(NSDictionary *)item;            // скачанный файл
@end
