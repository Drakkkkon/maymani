#import "MRBrowse.h"
#import "MRCatalog.h"
#import "MRLibrary.h"
#import "MRGameController.h"

// ---- значок консоли: цветной квадрат с буквой, как в макете ----
static UIImage *ConsoleIcon(NSString *hex, NSString *letter, float size) {
    UIGraphicsBeginImageContextWithOptions(CGSizeMake(size, size), NO, 0);
    CGContextRef g = UIGraphicsGetCurrentContext();
    CGRect r = CGRectMake(0, 0, size, size);
    UIBezierPath *p = [UIBezierPath bezierPathWithRoundedRect:CGRectInset(r, 0.5, 0.5) cornerRadius:size * 0.22f];
    [p addClip];
    UIColor *c = [MRCatalog colorFromHex:hex];
    CGFloat cs[8]; CGFloat rr, gg, bb, aa;
    [c getRed:&rr green:&gg blue:&bb alpha:&aa];
    cs[0] = MIN(1, rr + 0.2f); cs[1] = MIN(1, gg + 0.2f); cs[2] = MIN(1, bb + 0.2f); cs[3] = 1;
    cs[4] = rr * 0.7f; cs[5] = gg * 0.7f; cs[6] = bb * 0.7f; cs[7] = 1;
    CGColorSpaceRef sp = CGColorSpaceCreateDeviceRGB();
    CGGradientRef gr = CGGradientCreateWithColorComponents(sp, cs, NULL, 2);
    CGContextDrawLinearGradient(g, gr, CGPointMake(0, 0), CGPointMake(0, size), 0);
    CGGradientRelease(gr); CGColorSpaceRelease(sp);
    [[UIColor whiteColor] set];
    UIFont *f = [UIFont boldSystemFontOfSize:size * 0.55f];
    CGSize ts = [letter sizeWithFont:f];
    [letter drawInRect:CGRectMake(0, (size - ts.height) / 2, size, ts.height) withFont:f lineBreakMode:UILineBreakModeClip alignment:UITextAlignmentCenter];
    UIImage *im = UIGraphicsGetImageFromCurrentImageContext();
    UIGraphicsEndImageContext();
    return im;
}

void MRPlayGame(NSDictionary *game, UIViewController *from) {
    UIViewController *root = [UIApplication sharedApplication].keyWindow.rootViewController;
    MRGameController *g = [[MRGameController alloc] initWithGame:game];
    [root presentModalViewController:g animated:YES];
}

// ---- консоли ----
@implementation MRConsolesController {
    NSMutableArray *_rows;     // NSDictionary key/name... + «Все игры»
}
@synthesize detailNav = _detailNav;
- (id)init { return [super initWithStyle:UITableViewStylePlain]; }
- (void)viewDidLoad {
    [super viewDidLoad];
    self.title = @"Консоли";
    self.tableView.rowHeight = 56;
}
- (void)reload {
    [MRLibrary invalidate];
    _rows = [NSMutableArray array];
    [_rows addObject:[NSDictionary dictionaryWithObjectsAndKeys:@"Все игры", @"name", @"5a6a85", @"color", @"★", @"letter", nil]];
    for (NSDictionary *c in [MRCatalog consoles]) [_rows addObject:c];
    [self.tableView reloadData];
}
- (void)viewWillAppear:(BOOL)a { [super viewWillAppear:a]; [self reload]; }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return _rows.count; }
- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    UITableViewCell *c = [t dequeueReusableCellWithIdentifier:@"c"];
    if (!c) c = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleValue1 reuseIdentifier:@"c"];
    NSDictionary *d = [_rows objectAtIndex:ip.row];
    c.textLabel.text = [d objectForKey:@"name"];
    c.textLabel.font = [UIFont boldSystemFontOfSize:17];
    c.imageView.image = ConsoleIcon([d objectForKey:@"color"], [d objectForKey:@"letter"], 34);
    c.detailTextLabel.text = [NSString stringWithFormat:@"%d", [MRLibrary countForConsole:ip.row == 0 ? nil : [d objectForKey:@"key"]]];
    return c;
}
- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    NSDictionary *d = [_rows objectAtIndex:ip.row];
    MRGamesController *g = [[MRGamesController alloc] initWithConsole:ip.row == 0 ? nil : [d objectForKey:@"key"] mode:0];
    if (_detailNav) {
        UIBarButtonItem *keep = [[[_detailNav.viewControllers objectAtIndex:0] navigationItem] leftBarButtonItem];
        [_detailNav setViewControllers:[NSArray arrayWithObject:g] animated:NO];
        g.navigationItem.leftBarButtonItem = keep;
        [[NSNotificationCenter defaultCenter] postNotificationName:@"MRConsoleChosen" object:nil];
    } else [self.navigationController pushViewController:g animated:YES];
}
@end

// ---- игры ----
@implementation MRGamesController {
    NSString *_console;
    int _mode;
    NSArray *_all;            // все игры
    NSMutableArray *_secs;    // NSDictionary: title, items
    NSString *_filter;
    UISearchBar *_search;
}

- (id)initWithConsole:(NSString *)key mode:(int)mode {
    if ((self = [super initWithStyle:UITableViewStylePlain])) { _console = key; _mode = mode; }
    return self;
}
- (void)setConsole:(NSString *)key { _console = key; [self reload]; }

- (NSString *)titleText {
    if (_mode == 1) return @"Недавние";
    if (_mode == 2) return @"Избранное";
    NSDictionary *c = _console ? [MRCatalog consoleForKey:_console] : nil;
    return c ? [c objectForKey:@"name"] : @"Все игры";
}

- (void)viewDidLoad {
    [super viewDidLoad];
    self.tableView.rowHeight = 62;
    if (_mode == 0) {
        self.navigationItem.rightBarButtonItem = [[UIBarButtonItem alloc] initWithBarButtonSystemItem:UIBarButtonSystemItemRefresh target:self action:@selector(refreshList)];
        _search = [[UISearchBar alloc] initWithFrame:CGRectMake(0, 0, 320, 44)];
        _search.delegate = self;
        _search.placeholder = @"Поиск";
        self.tableView.tableHeaderView = _search;
    }
}

- (void)refreshList { [MRLibrary invalidate]; [self reload]; }
- (void)viewWillAppear:(BOOL)a { [super viewWillAppear:a]; [MRLibrary invalidate]; [self reload]; }

- (void)reload {
    self.title = [self titleText];
    if (_mode == 1) _all = [MRLibrary recentGames];
    else if (_mode == 2) _all = [MRLibrary favoriteGames];
    else _all = [MRLibrary gamesForConsole:_console];
    _secs = [NSMutableArray array];
    BOOL group = (_mode == 0);
    NSMutableDictionary *cur = nil;
    for (NSDictionary *g in _all) {
        NSString *n = [g objectForKey:@"name"];
        if (_filter.length && [n rangeOfString:_filter options:NSCaseInsensitiveSearch].location == NSNotFound) continue;
        NSString *L = group && n.length ? [[n substringToIndex:1] uppercaseString] : @"";
        if (!cur || ![[cur objectForKey:@"title"] isEqualToString:L]) {
            cur = [NSMutableDictionary dictionaryWithObjectsAndKeys:L, @"title", [NSMutableArray array], @"items", nil];
            [_secs addObject:cur];
        }
        [[cur objectForKey:@"items"] addObject:g];
    }
    [self.tableView reloadData];
}

- (void)searchBar:(UISearchBar *)sb textDidChange:(NSString *)t { _filter = t; [self reload]; }
- (void)searchBarSearchButtonClicked:(UISearchBar *)sb { [sb resignFirstResponder]; }

- (NSInteger)numberOfSectionsInTableView:(UITableView *)t { return _secs.count ? _secs.count : 1; }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return _secs.count ? [[[_secs objectAtIndex:s] objectForKey:@"items"] count] : 0; }
- (NSString *)tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s {
    if (!_secs.count) return nil;
    NSString *x = [[_secs objectAtIndex:s] objectForKey:@"title"];
    return x.length ? x : nil;
}
- (NSArray *)sectionIndexTitlesForTableView:(UITableView *)t {
    if (_mode != 0 || _secs.count < 4) return nil;
    NSMutableArray *a = [NSMutableArray array];
    for (NSDictionary *s in _secs) [a addObject:[s objectForKey:@"title"]];
    return a;
}
- (NSInteger)tableView:(UITableView *)t sectionForSectionIndexTitle:(NSString *)title atIndex:(NSInteger)i { return i; }

- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    UITableViewCell *c = [t dequeueReusableCellWithIdentifier:@"g"];
    if (!c) c = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleSubtitle reuseIdentifier:@"g"];
    NSDictionary *g = [[[_secs objectAtIndex:ip.section] objectForKey:@"items"] objectAtIndex:ip.row];
    NSDictionary *con = [MRCatalog consoleForKey:[g objectForKey:@"console"]];
    c.textLabel.text = [g objectForKey:@"name"];
    c.textLabel.font = [UIFont boldSystemFontOfSize:18];
    NSString *cid = [MRCatalog selectedCoreIdForConsole:[g objectForKey:@"console"]];
    c.detailTextLabel.text = [NSString stringWithFormat:@"%@ · ядро %@", [con objectForKey:@"name"], cid ? cid : @"—"];
    c.imageView.image = ConsoleIcon([con objectForKey:@"color"], [con objectForKey:@"letter"], 44);
    c.accessoryType = UITableViewCellAccessoryDisclosureIndicator;
    return c;
}

- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    NSDictionary *g = [[[_secs objectAtIndex:ip.section] objectForKey:@"items"] objectAtIndex:ip.row];
    [t deselectRowAtIndexPath:ip animated:YES];
    [_search resignFirstResponder];
    MRPlayGame(g, self);
}

- (UIView *)emptyHint {
    UILabel *l = [[UILabel alloc] initWithFrame:CGRectMake(20, 80, 400, 160)];
    l.numberOfLines = 0; l.backgroundColor = [UIColor clearColor]; l.textAlignment = UITextAlignmentCenter;
    l.textColor = [UIColor grayColor]; l.font = [UIFont systemFontOfSize:17];
    return l;
}

- (void)tableView:(UITableView *)t willDisplayCell:(UITableViewCell *)c forRowAtIndexPath:(NSIndexPath *)ip {}

- (void)viewDidAppear:(BOOL)a {
    [super viewDidAppear:a];
    if (_all.count == 0) {
        NSString *msg = _mode == 1 ? @"Здесь появятся игры, в которые вы играли." :
                        _mode == 2 ? @"Добавить игру в избранное можно в меню во время игры." :
                        @"Игр пока нет.\n\nЗагрузите игры по Wi-Fi с компьютера (вкладка «Настройки») или положите файлы в папку ROMs (iTunes, Filza, SSH). Подробнее — в «Настройки → Как положить игры».";
        UILabel *l = (UILabel *)[self emptyHint];
        l.text = msg;
        self.tableView.tableFooterView = l;
    } else self.tableView.tableFooterView = nil;
}
@end
