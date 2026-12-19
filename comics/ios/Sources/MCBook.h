#import <UIKit/UIKit.h>

typedef enum { MCBookCBZ = 0, MCBookPDF = 1, MCBookDir = 2 } MCBookKind;

// Одна книга (CBZ/ZIP, PDF или папка с картинками). Страницы отдаёт по одной, уменьшенными до нужного размера.
@interface MCBook : NSObject
@property (nonatomic, copy) NSString *path;       // полный путь
@property (nonatomic, copy) NSString *relPath;    // путь от Documents — идентификатор книги
@property (nonatomic, copy) NSString *title;
@property (nonatomic, copy) NSString *series;
@property (nonatomic, assign) MCBookKind kind;
@property (nonatomic, assign) unsigned long long size;
@property (nonatomic, assign) NSTimeInterval mtime;
@property (nonatomic, readonly, copy) NSString *error;   // почему не открылась (после -open)

- (BOOL)open;                                     // готовит чтение страниц; NO при ошибке (см. error)
- (NSInteger)pageCount;                           // 0, если не открыта
- (CGSize)sizeOfPage:(NSInteger)i;                // в пикселях, из заголовка файла (без распаковки картинки)
- (UIImage *)imageForPage:(NSInteger)i maxPixel:(CGFloat)px;   // нужно звать не с главного потока
- (void)close;
+ (UIImage *)decodeData:(NSData *)d maxPixel:(CGFloat)px;
@end
