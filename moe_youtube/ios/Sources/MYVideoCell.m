#import "MYVideoCell.h"

@implementation MYVideoCell
@synthesize thumb = _thumb, titleLabel = _titleLabel, metaLabel = _metaLabel, progress = _progress, videoId = _videoId;

- (id)initWithStyle:(UITableViewCellStyle)style reuseIdentifier:(NSString *)rid {
    self = [super initWithStyle:UITableViewCellStyleDefault reuseIdentifier:rid];
    if (self) {
        self.backgroundColor = [UIColor blackColor];
        self.contentView.backgroundColor = [UIColor blackColor];
        self.selectionStyle = UITableViewCellSelectionStyleGray;
        _thumb = [[UIImageView alloc] initWithFrame:CGRectMake(10, 9, 128, 72)];
        _thumb.backgroundColor = [UIColor darkGrayColor];
        _thumb.contentMode = UIViewContentModeScaleAspectFill;
        _thumb.clipsToBounds = YES;
        [self.contentView addSubview:_thumb];

        _titleLabel = [[UILabel alloc] init];
        _titleLabel.backgroundColor = [UIColor clearColor];
        _titleLabel.textColor = [UIColor whiteColor];
        _titleLabel.font = [UIFont boldSystemFontOfSize:16];
        _titleLabel.numberOfLines = 2;
        [self.contentView addSubview:_titleLabel];

        _metaLabel = [[UILabel alloc] init];
        _metaLabel.backgroundColor = [UIColor clearColor];
        _metaLabel.textColor = [UIColor lightGrayColor];
        _metaLabel.font = [UIFont systemFontOfSize:13];
        [self.contentView addSubview:_metaLabel];

        _progress = [[UIProgressView alloc] initWithProgressViewStyle:UIProgressViewStyleDefault];
        _progress.hidden = YES;
        [self.contentView addSubview:_progress];
    }
    return self;
}

- (void)layoutSubviews {
    [super layoutSubviews];
    CGFloat w = self.contentView.bounds.size.width;
    _titleLabel.frame = CGRectMake(148, 8, w - 158, 40);
    _metaLabel.frame = CGRectMake(148, 52, w - 158, 20);
    _progress.frame = CGRectMake(148, 78, w - 158, 10);
}

@end
