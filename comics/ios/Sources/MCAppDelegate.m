#import "MCAppDelegate.h"
#import "MCLibrary.h"
#import "MCSettings.h"
#import "MCStore.h"
#import "MCStation.h"

// Значки вкладок рисуем сами (iOS 5 берёт форму из альфа-канала)
static UIImage *TabIcon(int kind) {
    UIGraphicsBeginImageContextWithOptions(CGSizeMake(30, 30), NO, 0);
    CGContextRef g = UIGraphicsGetCurrentContext();
    [[UIColor blackColor] set];
    switch (kind) {
        case 0: // книги на полке
            CGContextFillRect(g, CGRectMake(4, 6, 6, 17)); CGContextFillRect(g, CGRectMake(12, 3, 6, 20));
            CGContextFillRect(g, CGRectMake(20, 8, 6, 15)); CGContextFillRect(g, CGRectMake(2, 24, 26, 2)); break;
        case 1: // открытая книга с закладкой
            CGContextSetLineWidth(g, 2.5f);
            CGContextMoveToPoint(g, 15, 8); CGContextAddCurveToPoint(g, 11, 5, 6, 5, 3, 6); CGContextAddLineToPoint(g, 3, 22); CGContextAddCurveToPoint(g, 6, 21, 11, 21, 15, 24);
            CGContextAddCurveToPoint(g, 19, 21, 24, 21, 27, 22); CGContextAddLineToPoint(g, 27, 6); CGContextAddCurveToPoint(g, 24, 5, 19, 5, 15, 8);
            CGContextMoveToPoint(g, 15, 8); CGContextAddLineToPoint(g, 15, 24); CGContextStrokePath(g); break;
        case 2: { // звезда
            CGContextBeginPath(g);
            for (int i = 0; i < 10; i++) {
                float a = -M_PI / 2 + i * M_PI / 5, r = (i % 2) ? 6 : 13;
                float x = 15 + cosf(a) * r, y = 16 + sinf(a) * r;
                if (i == 0) CGContextMoveToPoint(g, x, y); else CGContextAddLineToPoint(g, x, y);
            }
            CGContextClosePath(g); CGContextFillPath(g); break; }
        default: // шестерёнка
            CGContextSetLineWidth(g, 5); CGContextStrokeEllipseInRect(g, CGRectMake(5, 5, 20, 20));
            CGContextSetLineWidth(g, 3.5f);
            for (int i = 0; i < 8; i++) {
                float a = i * M_PI / 4;
                CGContextMoveToPoint(g, 15 + cosf(a) * 10, 15 + sinf(a) * 10); CGContextAddLineToPoint(g, 15 + cosf(a) * 14, 15 + sinf(a) * 14);
            }
            CGContextStrokePath(g);
    }
    UIImage *im = UIGraphicsGetImageFromCurrentImageContext();
    UIGraphicsEndImageContext();
    return im;
}

@implementation MCAppDelegate
@synthesize window = _window;

- (UINavigationController *)nav:(UIViewController *)vc icon:(int)icon {
    UINavigationController *n = [[UINavigationController alloc] initWithRootViewController:vc];
    n.tabBarItem = [[UITabBarItem alloc] initWithTitle:vc.title image:TabIcon(icon) tag:icon];
    return n;
}

- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)opts {
    [MCStore shared];
    self.window = [[UIWindow alloc] initWithFrame:[[UIScreen mainScreen] bounds]];
    self.window.backgroundColor = [UIColor whiteColor];
    UITabBarController *tabs = [[UITabBarController alloc] init];
    tabs.viewControllers = [NSArray arrayWithObjects:
        [self nav:[[MCLibraryController alloc] initWithMode:0] icon:0],
        [self nav:[[MCLibraryController alloc] initWithMode:1] icon:1],
        [self nav:[[MCLibraryController alloc] initWithMode:2] icon:2],
        [self nav:[[MCSettingsController alloc] init] icon:3], nil];
    self.window.rootViewController = tabs;
    [self.window makeKeyAndVisible];
    if (MCStore.shared.autoCheckStation) [[MCStation shared] refreshQuietly];
    return YES;
}

- (void)applicationDidBecomeActive:(UIApplication *)app {
    static BOOL first = YES;
    if (first) { first = NO; return; }
    if (MCStore.shared.autoCheckStation) [[MCStation shared] refreshQuietly];
}

@end
