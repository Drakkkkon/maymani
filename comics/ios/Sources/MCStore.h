#import <UIKit/UIKit.h>
#import "MCBook.h"

extern NSString *const MCLibraryChanged;     // книги добавились/удалились

// Настройки, состояние чтения (страница, избранное, закладки), поиск книг и кэш обложек.
@interface MCStore : NSObject
+ (MCStore *)shared;
@property (nonatomic, readonly) NSString *docs;
@property (nonatomic, readonly) NSString *booksDir;          // Documents/Comics — сюда складывает станция

- (NSArray *)scanBooks;                                      // можно звать из фона
- (void)deleteBook:(MCBook *)b;

// состояние чтения
- (NSInteger)pageOfBook:(MCBook *)b;                         // 0-based, 0 если не открывалась
- (NSInteger)pageCountOfBook:(MCBook *)b;                    // 0 — неизвестно
- (NSTimeInterval)lastReadOfBook:(MCBook *)b;
- (float)progressOfBook:(MCBook *)b;                         // 0…1
- (void)setPage:(NSInteger)p count:(NSInteger)n forBook:(MCBook *)b;
- (void)resetProgressOfBook:(MCBook *)b;
- (BOOL)isFavorite:(MCBook *)b;
- (void)setFavorite:(BOOL)f forBook:(MCBook *)b;
- (NSArray *)bookmarksOfBook:(MCBook *)b;                    // NSNumber, по возрастанию
- (BOOL)toggleBookmark:(NSInteger)page forBook:(MCBook *)b;  // YES — добавлена
- (void)saveNow;

// настройки
@property (nonatomic, assign) BOOL mangaRTL;
@property (nonatomic, assign) BOOL spreadLandscape;
@property (nonatomic, assign) BOOL edgeTap;
@property (nonatomic, assign) NSInteger pageAnim;            // 0 нет, 1 затухание, 2 листание
@property (nonatomic, assign) float brightness;              // <0 — как в системе
@property (nonatomic, assign) float warm;                    // 0…1
@property (nonatomic, assign) NSInteger background;          // 0 чёрный, 1 серый, 2 белый
@property (nonatomic, assign) NSInteger cachePages;          // 1, 3, 5
@property (nonatomic, assign) BOOL compress;
@property (nonatomic, assign) NSInteger viewMode;            // 0 список, 1 обложки, 2 крупные обложки
@property (nonatomic, assign) BOOL fitWidth;
@property (nonatomic, assign) BOOL autoCheckStation;
@property (nonatomic, assign) BOOL autoDownload;
@property (nonatomic, copy) NSString *stationAddress;        // «192.168.0.10:8765» или пусто
- (CGFloat)readerMaxPixel;

// обложки
- (UIImage *)coverForBook:(MCBook *)b;                       // из памяти или с диска, иначе nil (быстро)
- (void)requestCoverForBook:(MCBook *)b completion:(void (^)(UIImage *))cb;   // cb на главном потоке
- (unsigned long long)coverCacheBytes;
- (void)clearCoverCache;
@end
