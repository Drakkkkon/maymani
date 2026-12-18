#import <UIKit/UIKit.h>

@interface MYVideoCell : UITableViewCell
@property (nonatomic, strong) UIImageView *thumb;
@property (nonatomic, strong) UILabel *titleLabel;
@property (nonatomic, strong) UILabel *metaLabel;
@property (nonatomic, strong) UIProgressView *progress;   // для списка загрузок
@property (nonatomic, copy) NSString *videoId;
@end
