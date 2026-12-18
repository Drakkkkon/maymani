#import "MYIcons.h"

typedef void (^MYDraw)(CGContextRef c);

static UIImage *MYMakeIcon(MYDraw draw) {
    CGSize sz = CGSizeMake(30, 30);
    UIGraphicsBeginImageContextWithOptions(sz, NO, 0);
    CGContextRef c = UIGraphicsGetCurrentContext();
    CGContextSetStrokeColorWithColor(c, [UIColor blackColor].CGColor);
    CGContextSetFillColorWithColor(c, [UIColor blackColor].CGColor);
    CGContextSetLineWidth(c, 2.5);
    CGContextSetLineCap(c, kCGLineCapRound);
    CGContextSetLineJoin(c, kCGLineJoinRound);
    draw(c);
    UIImage *img = UIGraphicsGetImageFromCurrentImageContext();
    UIGraphicsEndImageContext();
    return img;
}

@implementation MYIcons

+ (UIImage *)search {
    return MYMakeIcon(^(CGContextRef c) {
        CGContextStrokeEllipseInRect(c, CGRectMake(5, 4, 14, 14));
        CGContextMoveToPoint(c, 17, 16); CGContextAddLineToPoint(c, 25, 25); CGContextStrokePath(c);
    });
}

+ (UIImage *)subscriptions {
    return MYMakeIcon(^(CGContextRef c) {
        CGContextStrokeRect(c, CGRectMake(4, 7, 22, 16));
        CGContextMoveToPoint(c, 12, 11); CGContextAddLineToPoint(c, 20, 15); CGContextAddLineToPoint(c, 12, 19);
        CGContextClosePath(c); CGContextFillPath(c);
    });
}

+ (UIImage *)later {
    return MYMakeIcon(^(CGContextRef c) {
        CGContextStrokeEllipseInRect(c, CGRectMake(4, 4, 22, 22));
        CGContextMoveToPoint(c, 15, 9); CGContextAddLineToPoint(c, 15, 15); CGContextAddLineToPoint(c, 20, 18);
        CGContextStrokePath(c);
    });
}

+ (UIImage *)downloads {
    return MYMakeIcon(^(CGContextRef c) {
        CGContextMoveToPoint(c, 15, 4); CGContextAddLineToPoint(c, 15, 18); CGContextStrokePath(c);
        CGContextMoveToPoint(c, 9, 13); CGContextAddLineToPoint(c, 15, 19); CGContextAddLineToPoint(c, 21, 13); CGContextStrokePath(c);
        CGContextMoveToPoint(c, 5, 25); CGContextAddLineToPoint(c, 25, 25); CGContextStrokePath(c);
    });
}

+ (UIImage *)settings {
    return MYMakeIcon(^(CGContextRef c) {
        CGFloat ys[3] = {8, 15, 22}, xs[3] = {10, 20, 13};
        for (int i = 0; i < 3; i++) {
            CGContextMoveToPoint(c, 4, ys[i]); CGContextAddLineToPoint(c, 26, ys[i]); CGContextStrokePath(c);
            CGContextFillEllipseInRect(c, CGRectMake(xs[i] - 3.5, ys[i] - 3.5, 7, 7));
        }
    });
}

@end
