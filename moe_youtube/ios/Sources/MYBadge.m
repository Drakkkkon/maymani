#import "MYBadge.h"
#import "MYApi.h"

static UITabBarItem *gItem = nil;

@implementation MYBadge

+ (void)setTabItem:(UITabBarItem *)item { gItem = item; }

+ (void)setCount:(NSInteger)n {
    if (n < 0) n = 0;
    [UIApplication sharedApplication].applicationIconBadgeNumber = n;
    gItem.badgeValue = (n > 0) ? [NSString stringWithFormat:@"%d", (int)n] : nil;
}

+ (void)refresh {
    if ([[MYApi serverAddress] length] == 0) return;
    [MYApi getPath:@"/api/subs" timeout:15 completion:^(NSDictionary *j, NSString *err) {
        if (err || !j) return;
        id n = [j objectForKey:@"new"];
        if ([n isKindOfClass:[NSNumber class]]) [MYBadge setCount:[n integerValue]];
    }];
}

@end
