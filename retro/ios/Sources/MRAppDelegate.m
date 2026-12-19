#import "MRAppDelegate.h"
#import "MRBrowse.h"
#import "MRPanels.h"
#import "MRCatalog.h"
#import "MREmu.h"
#import <AVFoundation/AVFoundation.h>

// Значки вкладок рисуем сами (iOS 5 берёт форму из альфа-канала)
static UIImage *TabIcon(int kind) {
    UIGraphicsBeginImageContextWithOptions(CGSizeMake(30, 30), NO, 0);
    CGContextRef g = UIGraphicsGetCurrentContext();
    [[UIColor blackColor] set];
    switch (kind) {
        case 0: // полки с играми
            CGContextFillRect(g, CGRectMake(4, 6, 6, 17)); CGContextFillRect(g, CGRectMake(12, 3, 6, 20));
            CGContextFillRect(g, CGRectMake(20, 8, 6, 15)); CGContextFillRect(g, CGRectMake(2, 24, 26, 2)); break;
        case 1: // часы
            CGContextSetLineWidth(g, 3); CGContextStrokeEllipseInRect(g, CGRectMake(4, 4, 22, 22));
            CGContextSetLineWidth(g, 2.5f); CGContextMoveToPoint(g, 15, 9); CGContextAddLineToPoint(g, 15, 16); CGContextAddLineToPoint(g, 20, 19); CGContextStrokePath(g); break;
        case 2: { // звезда
            CGContextBeginPath(g);
            for (int i = 0; i < 10; i++) {
                float a = -M_PI / 2 + i * M_PI / 5, r = (i % 2) ? 6 : 13;
                float x = 15 + cosf(a) * r, y = 16 + sinf(a) * r;
                if (i == 0) CGContextMoveToPoint(g, x, y); else CGContextAddLineToPoint(g, x, y);
            }
            CGContextClosePath(g); CGContextFillPath(g); break; }
        case 3: // микросхема
            CGContextFillRect(g, CGRectMake(8, 8, 14, 14));
            CGContextSetLineWidth(g, 2.5f);
            for (int i = 0; i < 3; i++) {
                float p = 11 + i * 4;
                CGContextMoveToPoint(g, p, 3); CGContextAddLineToPoint(g, p, 8); CGContextMoveToPoint(g, p, 22); CGContextAddLineToPoint(g, p, 27);
                CGContextMoveToPoint(g, 3, p); CGContextAddLineToPoint(g, 8, p); CGContextMoveToPoint(g, 22, p); CGContextAddLineToPoint(g, 27, p);
            }
            CGContextStrokePath(g); break;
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

@implementation MRAppDelegate {
    UISplitViewController *_split;
    UIPopoverController *_pop;
}
@synthesize window = _window;

- (UINavigationController *)nav:(UIViewController *)vc title:(NSString *)t icon:(int)icon {
    UINavigationController *n = [[UINavigationController alloc] initWithRootViewController:vc];
    n.tabBarItem = [[UITabBarItem alloc] initWithTitle:t image:TabIcon(icon) tag:icon];
    return n;
}

- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)opts {
    [MRCatalog prepareFolders];
    [[AVAudioSession sharedInstance] setCategory:AVAudioSessionCategoryPlayback error:nil];
    [[AVAudioSession sharedInstance] setActive:YES error:nil];

    self.window = [[UIWindow alloc] initWithFrame:[[UIScreen mainScreen] bounds]];
    self.window.backgroundColor = [UIColor blackColor];

    // «Библиотека»: слева консоли, справа игры
    MRConsolesController *cons = [[MRConsolesController alloc] init];
    UINavigationController *master = [[UINavigationController alloc] initWithRootViewController:cons];
    MRGamesController *games = [[MRGamesController alloc] initWithConsole:nil mode:0];
    UINavigationController *detail = [[UINavigationController alloc] initWithRootViewController:games];
    cons.detailNav = detail;
    _split = [[UISplitViewController alloc] init];
    _split.viewControllers = [NSArray arrayWithObjects:master, detail, nil];
    _split.delegate = self;
    _split.tabBarItem = [[UITabBarItem alloc] initWithTitle:@"Библиотека" image:TabIcon(0) tag:0];

    UITabBarController *tabs = [[UITabBarController alloc] init];
    tabs.viewControllers = [NSArray arrayWithObjects:
        _split,
        [self nav:[[MRGamesController alloc] initWithConsole:nil mode:1] title:@"Недавние" icon:1],
        [self nav:[[MRGamesController alloc] initWithConsole:nil mode:2] title:@"Избранное" icon:2],
        [self nav:[[MRCoresController alloc] init] title:@"Ядра" icon:3],
        [self nav:[[MRSettingsController alloc] init] title:@"Настройки" icon:4], nil];
    self.window.rootViewController = tabs;
    [self.window makeKeyAndVisible];
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(consoleChosen) name:@"MRConsoleChosen" object:nil];
    return YES;
}

// Разделённый экран: в портрете консоли прячутся в поповер
- (void)splitViewController:(UISplitViewController *)svc willHideViewController:(UIViewController *)vc withBarButtonItem:(UIBarButtonItem *)btn forPopoverController:(UIPopoverController *)pc {
    btn.title = @"Консоли";
    UINavigationController *d = [svc.viewControllers objectAtIndex:1];
    [[d.viewControllers objectAtIndex:0] navigationItem].leftBarButtonItem = btn;
    _pop = pc;
}
- (void)splitViewController:(UISplitViewController *)svc willShowViewController:(UIViewController *)vc invalidatingBarButtonItem:(UIBarButtonItem *)btn {
    UINavigationController *d = [svc.viewControllers objectAtIndex:1];
    [[d.viewControllers objectAtIndex:0] navigationItem].leftBarButtonItem = nil;
    _pop = nil;
}

- (void)consoleChosen { [_pop dismissPopoverAnimated:YES]; }
- (void)applicationWillResignActive:(UIApplication *)a { [[MREmu shared] flushSaveRam]; [MREmu shared].paused = YES; }
- (void)applicationDidBecomeActive:(UIApplication *)a { [MREmu shared].paused = NO; }
- (void)applicationDidEnterBackground:(UIApplication *)a { [[MREmu shared] flushSaveRam]; }
- (void)applicationDidReceiveMemoryWarning:(UIApplication *)a {}
@end
