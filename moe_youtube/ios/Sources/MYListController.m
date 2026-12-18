#import "MYListController.h"
#import "MYVideoCell.h"
#import "MYApi.h"
#import "MYStore.h"
#import "MYPlayer.h"
#import "MYDownloads.h"
#import "MYChannelController.h"

@implementation MYListController {
    NSMutableDictionary *_thumbs;
    NSDictionary *_actionItem;
    NSMutableArray *_actionTitles;
    UILabel *_flash;
}
@synthesize table = _table, statusLabel = _statusLabel, items = _items, tableTop = _tableTop,
    showsActionButton = _showsActionButton, inLaterList = _inLaterList;

- (id)initWithNibName:(NSString *)n bundle:(NSBundle *)b {
    self = [super initWithNibName:n bundle:b];
    if (self) {
        _showsActionButton = YES;
        _items = [NSArray array];
        _thumbs = [[NSMutableDictionary alloc] init];
    }
    return self;
}

- (void)loadView {
    UIView *v = [[UIView alloc] initWithFrame:[[UIScreen mainScreen] applicationFrame]];
    v.backgroundColor = [UIColor blackColor];
    self.view = v;

    _table = [[UITableView alloc] initWithFrame:CGRectMake(0, _tableTop, v.bounds.size.width, v.bounds.size.height - _tableTop)
                                          style:UITableViewStylePlain];
    _table.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
    _table.backgroundColor = [UIColor blackColor];
    _table.separatorColor = [UIColor darkGrayColor];
    _table.rowHeight = 90;
    _table.dataSource = self;
    _table.delegate = self;
    [v addSubview:_table];

    _statusLabel = [[UILabel alloc] initWithFrame:CGRectMake(40, 120, v.bounds.size.width - 80, 160)];
    _statusLabel.autoresizingMask = UIViewAutoresizingFlexibleWidth;
    _statusLabel.backgroundColor = [UIColor clearColor];
    _statusLabel.textColor = [UIColor lightGrayColor];
    _statusLabel.textAlignment = UITextAlignmentCenter;
    _statusLabel.numberOfLines = 0;
    _statusLabel.font = [UIFont systemFontOfSize:18];
    [v addSubview:_statusLabel];
}

- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }

- (void)didReceiveMemoryWarning {
    [_thumbs removeAllObjects];
    [super didReceiveMemoryWarning];
}

// ---------------------------------------------------------------- вспомогательное

- (void)setStatusText:(NSString *)t {
    _statusLabel.text = t ? t : @"";
    _statusLabel.hidden = ([t length] == 0);
}

- (void)setItems:(NSArray *)items emptyText:(NSString *)t {
    _items = items ? items : [NSArray array];
    [_table reloadData];
    [self setStatusText:([_items count] == 0) ? t : nil];
}

- (void)alertText:(NSString *)t {
    UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Мое_ютуб" message:t delegate:nil
                                      cancelButtonTitle:@"OK" otherButtonTitles:nil];
    [a show];
}

- (void)flash:(NSString *)t {
    if (!_flash) {
        _flash = [[UILabel alloc] init];
        _flash.backgroundColor = [UIColor colorWithWhite:0.2 alpha:0.95];
        _flash.textColor = [UIColor whiteColor];
        _flash.textAlignment = UITextAlignmentCenter;
        _flash.font = [UIFont systemFontOfSize:16];
        _flash.layer.cornerRadius = 10;
        _flash.autoresizingMask = UIViewAutoresizingFlexibleLeftMargin | UIViewAutoresizingFlexibleRightMargin | UIViewAutoresizingFlexibleTopMargin;
    }
    _flash.text = t;
    CGFloat w = MIN(520, self.view.bounds.size.width - 40);
    _flash.frame = CGRectMake((self.view.bounds.size.width - w) / 2, self.view.bounds.size.height - 70, w, 40);
    _flash.alpha = 1;
    [self.view addSubview:_flash];
    [NSObject cancelPreviousPerformRequestsWithTarget:self selector:@selector(hideFlash) object:nil];
    [self performSelector:@selector(hideFlash) withObject:nil afterDelay:2.0];
}

- (void)hideFlash {
    [UIView animateWithDuration:0.3 animations:^{ _flash.alpha = 0; } completion:^(BOOL f) { [_flash removeFromSuperview]; }];
}

- (NSString *)metaForItem:(NSDictionary *)it {
    NSString *ch = [it objectForKey:@"channel"];
    if (![ch isKindOfClass:[NSString class]]) ch = @"";
    NSString *dur = [MYApi durationString:[[it objectForKey:@"duration"] integerValue]];
    NSMutableArray *parts = [NSMutableArray array];
    if ([ch length]) [parts addObject:ch];
    if ([dur length]) [parts addObject:dur];
    id age = [it objectForKey:@"age"];
    if ([age isKindOfClass:[NSNumber class]]) [parts addObject:[MYApi agoString:[age integerValue]]];
    double pos = [MYStore positionForId:[it objectForKey:@"id"]];
    if (pos > 10) [parts addObject:[NSString stringWithFormat:@"▶ %@", [MYApi durationString:(NSInteger)pos]]];
    return [parts componentsJoinedByString:@"  ·  "];
}

- (UIImage *)cachedThumbForId:(NSString *)vid { return [_thumbs objectForKey:vid]; }

- (void)reloadData {}
- (BOOL)canDeleteRow:(NSInteger)row { return NO; }
- (void)deleteRow:(NSInteger)row {}

- (void)playItem:(NSDictionary *)it {
    [[MYPlayer shared] playItem:it audioOnly:NO];
}

// ---------------------------------------------------------------- таблица

- (NSInteger)tableView:(UITableView *)tv numberOfRowsInSection:(NSInteger)s { return [_items count]; }

- (UITableViewCell *)tableView:(UITableView *)tv cellForRowAtIndexPath:(NSIndexPath *)ip {
    static NSString *rid = @"video";
    MYVideoCell *cell = (MYVideoCell *)[tv dequeueReusableCellWithIdentifier:rid];
    if (!cell) cell = [[MYVideoCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:rid];
    NSDictionary *it = [_items objectAtIndex:ip.row];
    NSString *vid = [it objectForKey:@"id"];
    cell.videoId = vid;
    NSString *title = [it objectForKey:@"title"];
    if (![title isKindOfClass:[NSString class]]) title = @"";
    if ([[it objectForKey:@"new"] isKindOfClass:[NSNumber class]] && [[it objectForKey:@"new"] boolValue]) {
        title = [@"● " stringByAppendingString:title];
    }
    cell.titleLabel.text = title;
    cell.metaLabel.text = [self metaForItem:it];
    cell.progress.hidden = YES;
    cell.accessoryType = _showsActionButton ? UITableViewCellAccessoryDetailDisclosureButton : UITableViewCellAccessoryNone;
    UIImage *img = [_thumbs objectForKey:vid];
    cell.thumb.image = img;
    if (!img && [vid length] == 11) {
        [MYApi loadImagePath:[NSString stringWithFormat:@"/api/thumb/%@.jpg", vid] completion:^(UIImage *loaded) {
            if (!loaded) return;
            [_thumbs setObject:loaded forKey:vid];
            if ([cell.videoId isEqual:vid]) cell.thumb.image = loaded;
        }];
    }
    return cell;
}

- (void)tableView:(UITableView *)tv didSelectRowAtIndexPath:(NSIndexPath *)ip {
    [tv deselectRowAtIndexPath:ip animated:YES];
    [self playItem:[_items objectAtIndex:ip.row]];
}

- (BOOL)tableView:(UITableView *)tv canEditRowAtIndexPath:(NSIndexPath *)ip { return [self canDeleteRow:ip.row]; }

- (void)tableView:(UITableView *)tv commitEditingStyle:(UITableViewCellEditingStyle)style forRowAtIndexPath:(NSIndexPath *)ip {
    if (style == UITableViewCellEditingStyleDelete) [self deleteRow:ip.row];
}

- (NSString *)tableView:(UITableView *)tv titleForDeleteConfirmationButtonForRowAtIndexPath:(NSIndexPath *)ip {
    return @"Удалить";
}

// ---------------------------------------------------------------- меню действий (кнопка ⓘ)

- (void)tableView:(UITableView *)tv accessoryButtonTappedForRowWithIndexPath:(NSIndexPath *)ip {
    _actionItem = [_items objectAtIndex:ip.row];
    _actionTitles = [NSMutableArray array];
    [_actionTitles addObject:@"Играть"];
    [_actionTitles addObject:@"Только звук"];
    [_actionTitles addObject:@"Скачать на iPad"];
    [_actionTitles addObject:@"Скачать только звук"];
    [_actionTitles addObject:_inLaterList ? @"Убрать из «Смотреть позже»" : @"Смотреть позже"];
    NSString *cid = [_actionItem objectForKey:@"channel_id"];
    NSString *ch = [_actionItem objectForKey:@"channel"];
    if ([cid isKindOfClass:[NSString class]] && [cid length] == 24) {
        [_actionTitles addObject:[NSString stringWithFormat:@"Канал: %@", ([ch isKindOfClass:[NSString class]] && [ch length]) ? ch : @"открыть"]];
    }
    UIActionSheet *sheet = [[UIActionSheet alloc] initWithTitle:[_actionItem objectForKey:@"title"] delegate:self
                                              cancelButtonTitle:nil destructiveButtonTitle:nil otherButtonTitles:nil];
    for (NSString *t in _actionTitles) [sheet addButtonWithTitle:t];
    [sheet addButtonWithTitle:@"Отмена"];
    sheet.cancelButtonIndex = [_actionTitles count];
    UITableViewCell *cell = [tv cellForRowAtIndexPath:ip];
    [sheet showFromRect:cell.frame inView:tv animated:YES];
}

- (void)actionSheet:(UIActionSheet *)sheet clickedButtonAtIndex:(NSInteger)idx {
    if (idx < 0 || idx >= (NSInteger)[_actionTitles count] || !_actionItem) return;
    NSDictionary *it = _actionItem;
    NSString *t = [_actionTitles objectAtIndex:idx];
    if ([t isEqualToString:@"Играть"]) {
        [[MYPlayer shared] playItem:it audioOnly:NO];
    } else if ([t isEqualToString:@"Только звук"]) {
        [[MYPlayer shared] playItem:it audioOnly:YES];
    } else if ([t isEqualToString:@"Скачать на iPad"]) {
        [[MYDownloads shared] addItem:it audioOnly:NO];
        [self flash:@"Добавлено во вкладку «Скачанные»"];
    } else if ([t isEqualToString:@"Скачать только звук"]) {
        [[MYDownloads shared] addItem:it audioOnly:YES];
        [self flash:@"Звук добавлен во вкладку «Скачанные»"];
    } else if ([t isEqualToString:@"Смотреть позже"]) {
        [self addLater:it];
    } else if ([t hasPrefix:@"Убрать из"]) {
        [self removeLater:it];
    } else if ([t hasPrefix:@"Канал:"]) {
        NSString *ch = [it objectForKey:@"channel"];
        MYChannelController *c = [[MYChannelController alloc] initWithChannelId:[it objectForKey:@"channel_id"]
                                                                           name:([ch isKindOfClass:[NSString class]] ? ch : @"")];
        [self.navigationController pushViewController:c animated:YES];
    }
}

- (void)addLater:(NSDictionary *)it {
    NSString *path = [NSString stringWithFormat:@"/api/later/add?id=%@&title=%@&channel=%@&channel_id=%@&duration=%d",
                      [it objectForKey:@"id"],
                      [MYApi urlEncode:([[it objectForKey:@"title"] isKindOfClass:[NSString class]] ? [it objectForKey:@"title"] : @"")],
                      [MYApi urlEncode:([[it objectForKey:@"channel"] isKindOfClass:[NSString class]] ? [it objectForKey:@"channel"] : @"")],
                      ([[it objectForKey:@"channel_id"] isKindOfClass:[NSString class]] ? [it objectForKey:@"channel_id"] : @""),
                      (int)[[it objectForKey:@"duration"] integerValue]];
    [MYApi getPath:path timeout:15 completion:^(NSDictionary *j, NSString *err) {
        if (err) { [self alertText:err]; return; }
        [self flash:@"Добавлено в «Смотреть позже»"];
    }];
}

- (void)removeLater:(NSDictionary *)it {
    [MYApi getPath:[NSString stringWithFormat:@"/api/later/remove?id=%@", [it objectForKey:@"id"]] timeout:15
        completion:^(NSDictionary *j, NSString *err) {
        if (err) { [self alertText:err]; return; }
        [self reloadData];
    }];
}

@end
