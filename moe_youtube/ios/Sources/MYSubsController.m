#import "MYSubsController.h"
#import "MYChannelController.h"
#import "MYApi.h"
#import "MYBadge.h"

@implementation MYSubsController {
    UISegmentedControl *_seg;
    NSInteger _mode;           // 0 — новые видео, 1 — список каналов
    NSInteger _serial;
}

- (id)initWithNibName:(NSString *)n bundle:(NSBundle *)b {
    self = [super initWithNibName:n bundle:b];
    if (self) self.title = @"Подписки";
    return self;
}

- (void)viewDidLoad {
    [super viewDidLoad];
    _seg = [[UISegmentedControl alloc] initWithItems:[NSArray arrayWithObjects:@"Новое", @"Каналы", nil]];
    _seg.segmentedControlStyle = UISegmentedControlStyleBar;
    _seg.selectedSegmentIndex = 0;
    _seg.frame = CGRectMake(0, 0, 220, 30);
    [_seg addTarget:self action:@selector(modeChanged) forControlEvents:UIControlEventValueChanged];
    self.navigationItem.titleView = _seg;
    self.navigationItem.rightBarButtonItem =
        [[UIBarButtonItem alloc] initWithBarButtonSystemItem:UIBarButtonSystemItemRefresh target:self action:@selector(refreshNow)];
}

- (void)viewWillAppear:(BOOL)animated {
    [super viewWillAppear:animated];
    [self reloadData];
}

- (void)modeChanged {
    _mode = _seg.selectedSegmentIndex;
    self.showsActionButton = (_mode == 0);
    [self reloadData];
}

- (void)refreshNow {
    [self loadFeed:YES];
}

- (void)reloadData {
    self.showsActionButton = (_mode == 0);
    if (_mode == 0) [self loadFeed:NO]; else [self loadChannels];
}

- (void)loadFeed:(BOOL)refresh {
    if (_mode != 0) return;
    NSInteger serial = ++_serial;
    if ([self.items count] == 0) [self setStatusText:refresh ? @"Проверяю каналы…" : @"Загружаю…"];
    else if (refresh) [self flash:@"Проверяю каналы…"];
    NSString *path = [NSString stringWithFormat:@"/api/feed?n=100%@", refresh ? @"&refresh=1" : @""];
    [MYApi getPath:path timeout:refresh ? 90 : 25 completion:^(NSDictionary *j, NSString *err) {
        if (serial != _serial || _mode != 0) return;
        if (err) { [self setItems:[NSArray array] emptyText:err]; return; }
        NSArray *res = [j objectForKey:@"results"];
        [self setItems:([res isKindOfClass:[NSArray class]] ? res : [NSArray array])
             emptyText:@"Пока нет видео. Откройте канал (значок ⓘ у любого видео → «Канал») и нажмите «Подписаться». "
                       @"Или импортируйте подписки Google: на ПК откройте в браузере адрес сервера и /import."];
        // всё показанное считаем просмотренным, значок обнуляем
        [MYApi getPath:@"/api/feed/seen" timeout:15 completion:^(NSDictionary *j2, NSString *e2) {
            if (!e2) [MYBadge setCount:0];
        }];
    }];
}

- (void)loadChannels {
    NSInteger serial = ++_serial;
    [MYApi getPath:@"/api/subs" timeout:20 completion:^(NSDictionary *j, NSString *err) {
        if (serial != _serial || _mode != 1) return;
        if (err) { [self setItems:[NSArray array] emptyText:err]; return; }
        NSArray *res = [j objectForKey:@"subs"];
        [self setItems:([res isKindOfClass:[NSArray class]] ? res : [NSArray array])
             emptyText:@"Подписок пока нет."];
    }];
}

// ---------------------------------------------------------------- режим «Каналы»

- (UITableViewCell *)tableView:(UITableView *)tv cellForRowAtIndexPath:(NSIndexPath *)ip {
    if (_mode == 0) return [super tableView:tv cellForRowAtIndexPath:ip];
    static NSString *rid = @"chan";
    UITableViewCell *cell = [tv dequeueReusableCellWithIdentifier:rid];
    if (!cell) {
        cell = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:rid];
        cell.backgroundColor = [UIColor blackColor];
        cell.contentView.backgroundColor = [UIColor blackColor];
        cell.textLabel.textColor = [UIColor whiteColor];
        cell.textLabel.font = [UIFont boldSystemFontOfSize:18];
        cell.accessoryType = UITableViewCellAccessoryDisclosureIndicator;
    }
    cell.textLabel.text = [[self.items objectAtIndex:ip.row] objectForKey:@"name"];
    return cell;
}

- (CGFloat)tableView:(UITableView *)tv heightForRowAtIndexPath:(NSIndexPath *)ip {
    return (_mode == 0) ? 90 : 52;
}

- (void)tableView:(UITableView *)tv didSelectRowAtIndexPath:(NSIndexPath *)ip {
    if (_mode == 0) { [super tableView:tv didSelectRowAtIndexPath:ip]; return; }
    [tv deselectRowAtIndexPath:ip animated:YES];
    NSDictionary *c = [self.items objectAtIndex:ip.row];
    MYChannelController *vc = [[MYChannelController alloc] initWithChannelId:[c objectForKey:@"id"] name:[c objectForKey:@"name"]];
    [self.navigationController pushViewController:vc animated:YES];
}

- (BOOL)canDeleteRow:(NSInteger)row { return _mode == 1; }

- (void)deleteRow:(NSInteger)row {
    NSDictionary *c = [self.items objectAtIndex:row];
    NSMutableArray *a = [NSMutableArray arrayWithArray:self.items];
    [a removeObjectAtIndex:row];
    [self setItems:a emptyText:@"Подписок пока нет."];
    [MYApi getPath:[NSString stringWithFormat:@"/api/subs/remove?id=%@", [c objectForKey:@"id"]] timeout:15
        completion:^(NSDictionary *j, NSString *err) {}];
}

- (NSString *)tableView:(UITableView *)tv titleForDeleteConfirmationButtonForRowAtIndexPath:(NSIndexPath *)ip {
    return @"Отписаться";
}

@end
