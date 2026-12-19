#import <UIKit/UIKit.h>

@interface MRCoresController : UITableViewController
@end

@interface MRSettingsController : UITableViewController
@end

@interface MRTextController : UIViewController     // простой экран с текстом (помощь)
- (id)initWithTitle:(NSString *)title text:(NSString *)text;
@end
