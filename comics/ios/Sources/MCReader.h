#import <UIKit/UIKit.h>
#import "MCBook.h"

@interface MCReaderController : UIViewController <UIScrollViewDelegate, UIGestureRecognizerDelegate, UIPopoverControllerDelegate, UIActionSheetDelegate, UIAlertViewDelegate>
- (id)initWithBook:(MCBook *)b;
@end
