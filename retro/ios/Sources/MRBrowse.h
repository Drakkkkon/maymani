#import <UIKit/UIKit.h>

// Список консолей (левая колонка библиотеки)
@interface MRConsolesController : UITableViewController
@property (nonatomic, weak) UINavigationController *detailNav;
@end

// Список игр: console == nil — все, иначе ключ консоли; mode: 0 обычный, 1 недавние, 2 избранное
@interface MRGamesController : UITableViewController <UISearchBarDelegate>
- (id)initWithConsole:(NSString *)key mode:(int)mode;
- (void)setConsole:(NSString *)key;
@end

// Запуск игры из любого списка
void MRPlayGame(NSDictionary *game, UIViewController *from);
