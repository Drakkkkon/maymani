#import "MYAppDelegate.h"
#import "MYSearchController.h"
#import "MYSubsController.h"
#import "MYLaterController.h"
#import "MYDownloadsController.h"
#import "MYSettingsController.h"
#import "MYBadge.h"
#import "MYIcons.h"
#import "MYApi.h"
#import "MYStore.h"
#import "MYDiscovery.h"
#import "MYDownloads.h"
#import <AVFoundation/AVFoundation.h>

@implementation MYAppDelegate {
    UITabBarController *_tabs;
    NSTimer *_badgeTimer;
}
@synthesize window = _window;

- (UINavigationController *)navWith:(UIViewController *)vc title:(NSString *)t icon:(UIImage *)icon tag:(int)tag {
    UINavigationController *nav = [[UINavigationController alloc] initWithRootViewController:vc];
    nav.navigationBar.barStyle = UIBarStyleBlack;
    nav.tabBarItem = [[UITabBarItem alloc] initWithTitle:t image:icon tag:tag];
    return nav;
}

- (void)alertText:(NSString *)t {
    UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Мое_ютуб" message:t delegate:nil
                                      cancelButtonTitle:@"OK" otherButtonTitles:nil];
    [a show];
}

- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)launchOptions {
    // Звук должен идти и при выключенном экране, и при включённом беззвучном переключателе.
    NSError *err = nil;
    [[AVAudioSession sharedInstance] setCategory:AVAudioSessionCategoryPlayback error:&err];
    [[AVAudioSession sharedInstance] setActive:YES error:nil];

    self.window = [[UIWindow alloc] initWithFrame:[[UIScreen mainScreen] bounds]];
    self.window.backgroundColor = [UIColor blackColor];

    UINavigationController *n1 = [self navWith:[[MYSearchController alloc] initWithNibName:nil bundle:nil]
                                         title:@"Поиск" icon:[MYIcons search] tag:0];
    UINavigationController *n2 = [self navWith:[[MYSubsController alloc] initWithNibName:nil bundle:nil]
                                         title:@"Подписки" icon:[MYIcons subscriptions] tag:1];
    UINavigationController *n3 = [self navWith:[[MYLaterController alloc] initWithNibName:nil bundle:nil]
                                         title:@"Позже" icon:[MYIcons later] tag:2];
    UINavigationController *n4 = [self navWith:[[MYDownloadsController alloc] initWithNibName:nil bundle:nil]
                                         title:@"Скачанные" icon:[MYIcons downloads] tag:3];
    UINavigationController *n5 = [self navWith:[[MYSettingsController alloc] initWithNibName:nil bundle:nil]
                                         title:@"Настройки" icon:[MYIcons settings] tag:4];
    _tabs = [[UITabBarController alloc] init];
    _tabs.viewControllers = [NSArray arrayWithObjects:n1, n2, n3, n4, n5, nil];
    [MYBadge setTabItem:n2.tabBarItem];
    self.window.rootViewController = _tabs;
    [self.window makeKeyAndVisible];

    [self performSelector:@selector(afterLaunch) withObject:nil afterDelay:0.8];
    return YES;
}

- (void)afterLaunch {
    BOOL hadAddress = [[MYApi serverAddress] length] > 0;
    if (!hadAddress) {
        // первый запуск: ищем сервер сами
        [MYDiscovery discoverWithTimeout:5.0 completion:^(NSString *hostPort, NSString *name) {
            if (hostPort) {
                [MYApi setServerAddress:hostPort];
                [self alertText:[NSString stringWithFormat:@"Нашёл сервер%@: %@. Можно искать видео!",
                                 [name length] ? [NSString stringWithFormat:@" «%@»", name] : @"", hostPort]];
                [MYBadge refresh];
                [[MYDownloads shared] resumePending];
            } else {
                _tabs.selectedIndex = 4;
                [self alertText:@"Не нашёл сервер автоматически. Запустите «Мое_ютуб сервер» на ПК (iPad и ПК — в одной сети Wi-Fi) и нажмите «Найти ПК автоматически» или введите адрес вручную."];
            }
        }];
    } else {
        // адрес есть — проверим; если ПК теперь по другому адресу (или это другой ПК), найдём заново
        [MYApi getPath:@"/api/ping" timeout:4 completion:^(NSDictionary *j, NSString *err) {
            if (!err) { [[MYDownloads shared] resumePending]; return; }
            [MYDiscovery discoverWithTimeout:3.0 completion:^(NSString *hostPort, NSString *name) {
                if (hostPort && ![hostPort isEqualToString:[MYApi serverAddress]]) {
                    [MYApi setServerAddress:hostPort];
                    [self alertText:[NSString stringWithFormat:@"Адрес сервера обновлён: %@", hostPort]];
                    [MYBadge refresh];
                    [[MYDownloads shared] resumePending];
                }
            }];
        }];
    }
    NSString *seen = [MYStore lastVersionSeen];
    if (![seen isEqualToString:MY_APP_VERSION]) {
        [MYStore setLastVersionSeen:MY_APP_VERSION];
        if (seen) {   // не показываем при самом первом запуске
            UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Что нового" message:[MYSettingsController whatsNewText]
                                                       delegate:nil cancelButtonTitle:@"OK" otherButtonTitles:nil];
            [a show];
        }
    }
}

- (void)applicationDidBecomeActive:(UIApplication *)application {
    [MYBadge refresh];
    [_badgeTimer invalidate];
    _badgeTimer = [NSTimer scheduledTimerWithTimeInterval:300 target:self selector:@selector(tick) userInfo:nil repeats:YES];
}

- (void)applicationWillResignActive:(UIApplication *)application {
    [_badgeTimer invalidate];
    _badgeTimer = nil;
}

- (void)tick { [MYBadge refresh]; }

@end
