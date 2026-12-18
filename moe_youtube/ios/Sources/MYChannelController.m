#import "MYChannelController.h"
#import "MYApi.h"

@implementation MYChannelController {
    NSString *_cid;
    NSString *_name;
    BOOL _subscribed;
    BOOL _loaded;
    NSInteger _serial;
}

- (id)initWithChannelId:(NSString *)cid name:(NSString *)name {
    self = [super initWithNibName:nil bundle:nil];
    if (self) {
        _cid = [cid copy];
        _name = [name copy];
        self.title = [_name length] ? _name : @"Канал";
    }
    return self;
}

- (void)updateSubButton {
    if (!_loaded) { self.navigationItem.rightBarButtonItem = nil; return; }
    self.navigationItem.rightBarButtonItem =
        [[UIBarButtonItem alloc] initWithTitle:_subscribed ? @"Отписаться" : @"Подписаться"
                                         style:_subscribed ? UIBarButtonItemStyleBordered : UIBarButtonItemStyleDone
                                        target:self action:@selector(toggleSub)];
}

- (void)viewDidLoad {
    [super viewDidLoad];
    [self reloadData];
}

- (void)reloadData {
    NSInteger serial = ++_serial;
    [self setItems:[NSArray array] emptyText:nil];
    [self setStatusText:@"Загружаю видео канала…"];
    NSString *path = [NSString stringWithFormat:@"/api/channel?id=%@&n=40", _cid];
    [MYApi getPath:path timeout:90 completion:^(NSDictionary *j, NSString *err) {
        if (serial != _serial) return;
        if (err) { [self setStatusText:err]; return; }
        NSDictionary *ch = [j objectForKey:@"channel"];
        if ([ch isKindOfClass:[NSDictionary class]]) {
            NSString *n = [ch objectForKey:@"name"];
            if ([n isKindOfClass:[NSString class]] && [n length]) { _name = n; self.title = n; }
            _subscribed = [[ch objectForKey:@"subscribed"] boolValue];
            _loaded = YES;
            [self updateSubButton];
        }
        NSArray *res = [j objectForKey:@"results"];
        [self setItems:([res isKindOfClass:[NSArray class]] ? res : [NSArray array]) emptyText:@"На канале нет видео."];
    }];
}

- (void)toggleSub {
    NSString *path = _subscribed
        ? [NSString stringWithFormat:@"/api/subs/remove?id=%@", _cid]
        : [NSString stringWithFormat:@"/api/subs/add?id=%@&name=%@", _cid, [MYApi urlEncode:(_name ? _name : @"")]];
    [MYApi getPath:path timeout:15 completion:^(NSDictionary *j, NSString *err) {
        if (err) { [self alertText:err]; return; }
        _subscribed = !_subscribed;
        [self updateSubButton];
        [self flash:_subscribed ? @"Вы подписались. Новые видео появятся во вкладке «Подписки»" : @"Вы отписались"];
    }];
}

@end
