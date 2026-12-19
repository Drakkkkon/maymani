#import <Foundation/Foundation.h>

// Чтение CBZ/ZIP без внешних библиотек: центральный каталог + inflate (zlib из системы).
// Держит файл открытым, страницы читает по одной — всю книгу в память не загружает.
@interface MCZip : NSObject
+ (MCZip *)openPath:(NSString *)path;          // nil, если это не ZIP
@property (nonatomic, readonly) NSArray *names;      // имена картинок в естественном порядке (1, 2, 10)
@property (nonatomic, readonly) BOOL hasWebP;        // были страницы WebP (iOS 5 их не откроет)
- (NSData *)dataAtIndex:(NSUInteger)i;               // nil при ошибке
@end
