#import "AG.h"

@interface GameVC : UIViewController <UIAlertViewDelegate>
- (id)initWithTrack:(NSDictionary *)track composer:(NSString *)composer diff:(NSInteger)diff speed:(NSInteger)speed;
@property (nonatomic, copy) void (^onClose)(void);
@end
