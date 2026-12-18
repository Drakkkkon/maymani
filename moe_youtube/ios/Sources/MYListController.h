#import <UIKit/UIKit.h>

// Общая основа для всех списков видео (поиск, подписки, канал, «позже», загрузки).
@interface MYListController : UIViewController <UITableViewDataSource, UITableViewDelegate, UIActionSheetDelegate>
@property (nonatomic, strong) UITableView *table;
@property (nonatomic, strong) UILabel *statusLabel;
@property (nonatomic, strong) NSArray *items;
@property (nonatomic, assign) CGFloat tableTop;            // отступ сверху (для строки поиска)
@property (nonatomic, assign) BOOL showsActionButton;      // кнопка ⓘ справа в строке (по умолчанию да)
@property (nonatomic, assign) BOOL inLaterList;            // действие «Убрать из Смотреть позже»

- (void)setItems:(NSArray *)items emptyText:(NSString *)t;
- (void)setStatusText:(NSString *)t;
- (void)alertText:(NSString *)t;
- (void)flash:(NSString *)t;                               // короткая подсказка внизу экрана
- (NSString *)metaForItem:(NSDictionary *)it;              // вторая строка в ячейке
- (void)playItem:(NSDictionary *)it;                       // нажатие на строку
- (BOOL)canDeleteRow:(NSInteger)row;
- (void)deleteRow:(NSInteger)row;
- (void)reloadData;                                        // перечитать с сервера (по умолчанию ничего)
- (UIImage *)cachedThumbForId:(NSString *)vid;
@end
