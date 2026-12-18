#import "MYSearchController.h"
#import "MYChannelController.h"
#import "MYApi.h"
#import "MYStore.h"

@implementation MYSearchController {
    UISearchBar *_bar;
    NSInteger _serial;
    BOOL _showingRecent;
}

- (id)initWithNibName:(NSString *)n bundle:(NSBundle *)b {
    self = [super initWithNibName:n bundle:b];
    if (self) self.title = @"Мое_ютуб";
    return self;
}

- (void)loadView {
    self.tableTop = 44;
    [super loadView];
    _bar = [[UISearchBar alloc] initWithFrame:CGRectMake(0, 0, self.view.bounds.size.width, 44)];
    _bar.autoresizingMask = UIViewAutoresizingFlexibleWidth;
    _bar.barStyle = UIBarStyleBlack;
    _bar.placeholder = @"Поиск на YouTube или ссылка на видео";
    _bar.autocapitalizationType = UITextAutocapitalizationTypeNone;
    _bar.autocorrectionType = UITextAutocorrectionTypeNo;
    _bar.delegate = self;
    [self.view addSubview:_bar];
}

- (void)viewDidLoad {
    [super viewDidLoad];
    [self showRecent];
}

- (void)viewWillAppear:(BOOL)animated {
    [super viewWillAppear:animated];
    if (_showingRecent) [self showRecent];       // обновить отметки «▶ минута»
}

- (void)showRecent {
    [_bar resignFirstResponder];
    _serial++;
    _showingRecent = YES;
    NSArray *r = [MYStore recent];
    [self setItems:r emptyText:@"Введите, что хотите посмотреть, в строке поиска сверху — или вставьте ссылку на видео, плейлист или канал YouTube."];
    [self.table setContentOffset:CGPointZero animated:NO];
    self.navigationItem.leftBarButtonItem = ([r count] > 0)
        ? [[UIBarButtonItem alloc] initWithTitle:@"Очистить недавние" style:UIBarButtonItemStyleBordered target:self action:@selector(clearRecent)]
        : nil;
}

- (void)clearRecent {
    [MYStore clearRecent];
    [self showRecent];
}

- (void)searchBarSearchButtonClicked:(UISearchBar *)bar {
    [bar resignFirstResponder];
    NSString *q = [bar.text stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
    if ([q length] == 0) { [self showRecent]; return; }
    _showingRecent = NO;
    self.navigationItem.leftBarButtonItem =
        [[UIBarButtonItem alloc] initWithTitle:@"Недавние" style:UIBarButtonItemStyleBordered target:self action:@selector(showRecent)];
    [self setItems:[NSArray array] emptyText:nil];
    [self setStatusText:@"Ищу…"];
    NSInteger serial = ++_serial;
    NSString *path = [NSString stringWithFormat:@"/api/search?n=25&q=%@", [MYApi urlEncode:q]];
    [MYApi getPath:path timeout:60 completion:^(NSDictionary *j, NSString *err) {
        if (serial != _serial) return;
        if (err) { [self setStatusText:err]; return; }
        NSDictionary *ch = [j objectForKey:@"channel"];
        if ([ch isKindOfClass:[NSDictionary class]] && [[ch objectForKey:@"id"] length] == 24) {
            [self setStatusText:nil];
            MYChannelController *c = [[MYChannelController alloc] initWithChannelId:[ch objectForKey:@"id"] name:[ch objectForKey:@"name"]];
            [self.navigationController pushViewController:c animated:YES];
            return;
        }
        NSArray *res = [j objectForKey:@"results"];
        [self setItems:([res isKindOfClass:[NSArray class]] ? res : [NSArray array]) emptyText:@"Ничего не найдено."];
        [self.table setContentOffset:CGPointZero animated:NO];
    }];
}

- (void)searchBarCancelButtonClicked:(UISearchBar *)bar { [bar resignFirstResponder]; }

@end
