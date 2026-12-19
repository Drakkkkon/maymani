#import <UIKit/UIKit.h>
#import "MCBook.h"

// mode 0 — «Библиотека», 1 — «Продолжить», 2 — «Избранное»
@interface MCLibraryController : UIViewController <UITableViewDataSource, UITableViewDelegate, UISearchBarDelegate, UIActionSheetDelegate, UIAlertViewDelegate>
- (id)initWithMode:(int)mode;
- (void)openBook:(MCBook *)b;
@end

@interface MCCoverView : UIControl
@property (nonatomic, strong) MCBook *book;
- (void)configureWithBook:(MCBook *)b width:(CGFloat)w height:(CGFloat)h editing:(BOOL)editing large:(BOOL)large;
@end
