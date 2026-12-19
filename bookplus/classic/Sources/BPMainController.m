// Book Plus Classic: упаковка заказов на iPad 1 (iOS 5). Слева заказы, справа выбранный заказ.
#import "BPMainController.h"
#import "BPApi.h"
#import "MYVersion.h"
#import <QuartzCore/QuartzCore.h>

#pragma mark - мелочи

static UIColor *BPColorHex(NSString *hex) {
    if ([hex length] != 7 || ![hex hasPrefix:@"#"]) return [UIColor colorWithWhite:0.72 alpha:1];
    unsigned v = 0; [[NSScanner scannerWithString:[hex substringFromIndex:1]] scanHexInt:&v];
    return [UIColor colorWithRed:((v >> 16) & 255) / 255.0 green:((v >> 8) & 255) / 255.0 blue:(v & 255) / 255.0 alpha:1];
}
static NSString *BPNum(id n) { return [NSString stringWithFormat:@"%@", n ?: @0]; }
static NSString *BPMoney(long long v) {
    NSNumberFormatter *f = [[NSNumberFormatter alloc] init];
    [f setNumberStyle:NSNumberFormatterDecimalStyle]; [f setGroupingSeparator:@" "]; [f setUsesGroupingSeparator:YES];
    return [[f stringFromNumber:[NSNumber numberWithLongLong:v]] stringByAppendingString:@" ₸"];
}
static NSString *BPBooks(NSInteger n) {
    NSInteger m = n % 100, k = n % 10;
    NSString *w = (m > 10 && m < 15) ? @"книг" : k == 1 ? @"книга" : (k >= 2 && k <= 4) ? @"книги" : @"книг";
    return [NSString stringWithFormat:@"%ld %@", (long)n, w];
}

#pragma mark - ячейка заказа

@interface BPOrderCell : UITableViewCell
@property (strong) UILabel *mk, *num, *when, *info;
@property (strong) UIProgressView *bar;
@end
@implementation BPOrderCell
- (id)initWithStyle:(UITableViewCellStyle)s reuseIdentifier:(NSString *)r {
    self = [super initWithStyle:s reuseIdentifier:r];
    if (self) {
        self.mk = [self lbl:12 bold:YES color:[UIColor whiteColor]]; self.mk.textAlignment = UITextAlignmentCenter;
        self.mk.layer.cornerRadius = 4; self.mk.clipsToBounds = YES;
        self.num = [self lbl:17 bold:YES color:[UIColor blackColor]];
        self.when = [self lbl:13 bold:NO color:[UIColor grayColor]]; self.when.textAlignment = UITextAlignmentRight;
        self.info = [self lbl:13 bold:NO color:[UIColor darkGrayColor]];
        self.bar = [[UIProgressView alloc] initWithProgressViewStyle:UIProgressViewStyleDefault];
        [self.contentView addSubview:self.bar];
    }
    return self;
}
- (UILabel *)lbl:(CGFloat)sz bold:(BOOL)b color:(UIColor *)c {
    UILabel *l = [[UILabel alloc] init]; l.backgroundColor = [UIColor clearColor]; l.textColor = c;
    l.font = b ? [UIFont boldSystemFontOfSize:sz] : [UIFont systemFontOfSize:sz]; [self.contentView addSubview:l]; return l;
}
- (void)layoutSubviews {
    [super layoutSubviews];
    CGFloat w = self.contentView.bounds.size.width;
    self.mk.frame = CGRectMake(10, 9, 50, 20);
    self.num.frame = CGRectMake(68, 7, w - 68 - 70, 24);
    self.when.frame = CGRectMake(w - 70, 9, 62, 20);
    self.info.frame = CGRectMake(10, 36, w - 20, 18);
    self.bar.frame = CGRectMake(10, 60, w - 20, 9);
}
@end

#pragma mark - ячейка книги

@interface BPItemCell : UITableViewCell
@property (strong) UIView *cover;
@property (strong) UILabel *ttl, *sub, *shelfCap, *shelf, *tick;
@end
@implementation BPItemCell
- (id)initWithStyle:(UITableViewCellStyle)s reuseIdentifier:(NSString *)r {
    self = [super initWithStyle:s reuseIdentifier:r];
    if (self) {
        self.cover = [[UIView alloc] init]; self.cover.layer.cornerRadius = 3; [self.contentView addSubview:self.cover];
        self.ttl = [self lbl:17 bold:YES color:[UIColor blackColor]];
        self.sub = [self lbl:13 bold:NO color:[UIColor grayColor]];
        self.shelfCap = [self lbl:11 bold:NO color:[UIColor grayColor]]; self.shelfCap.textAlignment = UITextAlignmentRight; self.shelfCap.text = @"Полка";
        self.shelf = [self lbl:20 bold:YES color:[UIColor blackColor]]; self.shelf.textAlignment = UITextAlignmentRight;
        self.tick = [self lbl:26 bold:NO color:[UIColor grayColor]]; self.tick.textAlignment = UITextAlignmentCenter;
    }
    return self;
}
- (UILabel *)lbl:(CGFloat)sz bold:(BOOL)b color:(UIColor *)c {
    UILabel *l = [[UILabel alloc] init]; l.backgroundColor = [UIColor clearColor]; l.textColor = c;
    l.font = b ? [UIFont boldSystemFontOfSize:sz] : [UIFont systemFontOfSize:sz]; [self.contentView addSubview:l]; return l;
}
- (void)layoutSubviews {
    [super layoutSubviews];
    CGFloat w = self.contentView.bounds.size.width;
    self.cover.frame = CGRectMake(12, 12, 34, 48);
    self.tick.frame = CGRectMake(w - 44, 20, 36, 32);
    self.shelfCap.frame = CGRectMake(w - 150, 12, 100, 14);
    self.shelf.frame = CGRectMake(w - 150, 28, 100, 26);
    self.ttl.frame = CGRectMake(58, 12, w - 58 - 160, 24);
    self.sub.frame = CGRectMake(58, 38, w - 58 - 160, 18);
}
@end

#pragma mark - окно подключения

@interface BPConnectController : UIViewController
@property (copy) void (^onDone)(void);
@property (strong) UITextField *addr, *pin;
@property (strong) UILabel *msg;
@end
@implementation BPConnectController
- (void)viewDidLoad {
    [super viewDidLoad];
    self.title = @"Подключение";
    self.view.backgroundColor = [UIColor groupTableViewBackgroundColor];
    self.navigationItem.leftBarButtonItem = [[UIBarButtonItem alloc] initWithTitle:@"Закрыть" style:UIBarButtonItemStyleBordered target:self action:@selector(close)];
    UILabel *help = [[UILabel alloc] initWithFrame:CGRectMake(20, 20, 480, 80)];
    help.numberOfLines = 4; help.backgroundColor = [UIColor clearColor]; help.font = [UIFont systemFontOfSize:15]; help.textColor = [UIColor darkGrayColor];
    help.text = @"Откройте на компьютере программу Book Plus Windows: «Настройки → iPad для упаковки и телефон». Впишите сюда адрес и код оттуда. Компьютер и iPad должны быть в одной сети Wi-Fi.";
    [self.view addSubview:help];
    self.addr = [self field:CGRectMake(20, 112, 480, 40) placeholder:@"Адрес, например 192.168.1.20:8765" secure:NO];
    self.addr.text = [BPApi address]; self.addr.keyboardType = UIKeyboardTypeURL;
    self.pin = [self field:CGRectMake(20, 162, 480, 40) placeholder:@"Код из 4 цифр" secure:NO];
    self.pin.text = [BPApi code]; self.pin.keyboardType = UIKeyboardTypeNumberPad;
    UIButton *b = [UIButton buttonWithType:UIButtonTypeRoundedRect];
    b.frame = CGRectMake(20, 216, 200, 44); [b setTitle:@"Подключиться" forState:UIControlStateNormal];
    b.titleLabel.font = [UIFont boldSystemFontOfSize:18];
    [b addTarget:self action:@selector(connect) forControlEvents:UIControlEventTouchUpInside]; [self.view addSubview:b];
    self.msg = [[UILabel alloc] initWithFrame:CGRectMake(20, 272, 480, 40)];
    self.msg.numberOfLines = 2; self.msg.backgroundColor = [UIColor clearColor]; self.msg.font = [UIFont boldSystemFontOfSize:15]; [self.view addSubview:self.msg];
    UILabel *ver = [[UILabel alloc] initWithFrame:CGRectMake(20, 330, 480, 20)];
    ver.backgroundColor = [UIColor clearColor]; ver.font = [UIFont systemFontOfSize:12]; ver.textColor = [UIColor grayColor];
    ver.text = [@"Book Plus Classic " stringByAppendingString:MY_APP_VERSION]; [self.view addSubview:ver];
}
- (UITextField *)field:(CGRect)r placeholder:(NSString *)p secure:(BOOL)s {
    UITextField *f = [[UITextField alloc] initWithFrame:r]; f.borderStyle = UITextBorderStyleRoundedRect; f.placeholder = p; f.font = [UIFont systemFontOfSize:19];
    f.autocorrectionType = UITextAutocorrectionTypeNo; f.autocapitalizationType = UITextAutocapitalizationTypeNone; f.clearButtonMode = UITextFieldViewModeWhileEditing;
    [self.view addSubview:f]; return f;
}
- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }
- (void)close { [self dismissModalViewControllerAnimated:YES]; }
- (void)connect {
    NSString *a = [self.addr.text stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceCharacterSet]];
    if ([a length] == 0) { self.msg.textColor = [UIColor redColor]; self.msg.text = @"Впишите адрес программы"; return; }
    NSString *oldA = [BPApi address], *oldC = [BPApi code];
    [BPApi setAddress:a code:[self.pin.text stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceCharacterSet]]];
    self.msg.textColor = [UIColor darkGrayColor]; self.msg.text = @"Проверяю…";
    [BPApi get:@"/api/ping" done:^(NSDictionary *j, NSString *err) {
        if (j && [[j objectForKey:@"ok"] boolValue]) {
            [self dismissModalViewControllerAnimated:YES];
            if (self.onDone) self.onDone();
        } else {
            [BPApi setAddress:oldA code:oldC];
            self.msg.textColor = [UIColor redColor]; self.msg.text = err ?: @"Программа не ответила";
        }
    }];
}
@end

#pragma mark - главный экран

@interface BPMainController ()
@property (strong) UISegmentedControl *seg;
@property (strong) UITableView *ordersTable, *itemsTable;
@property (strong) UIView *detail, *inputRow;
@property (strong) UILabel *head, *headSub, *empty, *hint, *banner;
@property (strong) UIProgressView *bar;
@property (strong) UITextField *codeField;
@property (strong) UIButton *markBtn, *finishBtn;
@property (strong) NSArray *orders;
@property (strong) NSDictionary *counts, *order;
@property (assign) NSInteger openId;
@property (copy) NSString *filter;
@property (strong) NSTimer *timer;
@property (copy) NSString *errText;
@end

@implementation BPMainController

- (void)viewDidLoad {
    [super viewDidLoad];
    self.title = @"Book+";
    self.view.backgroundColor = [UIColor groupTableViewBackgroundColor];
    self.filter = @"wait"; self.orders = @[]; self.counts = @{};
    self.navigationItem.rightBarButtonItem = [[UIBarButtonItem alloc] initWithTitle:@"Подключение" style:UIBarButtonItemStyleBordered target:self action:@selector(showConnect)];
    self.navigationItem.leftBarButtonItem = [[UIBarButtonItem alloc] initWithBarButtonSystemItem:UIBarButtonSystemItemRefresh target:self action:@selector(reload)];

    self.seg = [[UISegmentedControl alloc] initWithItems:@[@"Ждут", @"Упаковано", @"Все"]];
    self.seg.segmentedControlStyle = UISegmentedControlStyleBar; self.seg.selectedSegmentIndex = 0;
    [self.seg addTarget:self action:@selector(filterChanged) forControlEvents:UIControlEventValueChanged];
    [self.view addSubview:self.seg];

    self.ordersTable = [[UITableView alloc] initWithFrame:CGRectZero style:UITableViewStylePlain];
    self.ordersTable.dataSource = self; self.ordersTable.delegate = self; self.ordersTable.rowHeight = 78;
    [self.view addSubview:self.ordersTable];

    self.detail = [[UIView alloc] init]; self.detail.backgroundColor = [UIColor whiteColor]; [self.view addSubview:self.detail];
    self.head = [self label:22 bold:YES]; self.headSub = [self label:14 bold:NO]; self.headSub.textColor = [UIColor grayColor];
    self.bar = [[UIProgressView alloc] initWithProgressViewStyle:UIProgressViewStyleDefault]; [self.detail addSubview:self.bar];
    self.inputRow = [[UIView alloc] init]; [self.detail addSubview:self.inputRow];
    self.hint = [self label:14 bold:NO]; self.hint.textColor = [UIColor darkGrayColor]; self.hint.numberOfLines = 2;
    self.codeField = [[UITextField alloc] init]; self.codeField.borderStyle = UITextBorderStyleRoundedRect; self.codeField.font = [UIFont systemFontOfSize:20];
    self.codeField.placeholder = @"Номер книги или штрихкод"; self.codeField.keyboardType = UIKeyboardTypeNumberPad; self.codeField.delegate = self;
    self.codeField.autocorrectionType = UITextAutocorrectionTypeNo; self.codeField.clearButtonMode = UITextFieldViewModeWhileEditing;
    [self.inputRow addSubview:self.codeField];
    self.markBtn = [UIButton buttonWithType:UIButtonTypeRoundedRect]; [self.markBtn setTitle:@"Пробить" forState:UIControlStateNormal];
    self.markBtn.titleLabel.font = [UIFont boldSystemFontOfSize:18]; [self.markBtn addTarget:self action:@selector(markTapped) forControlEvents:UIControlEventTouchUpInside];
    [self.inputRow addSubview:self.markBtn];
    self.finishBtn = [UIButton buttonWithType:UIButtonTypeRoundedRect]; [self.finishBtn setTitle:@"Упаковано" forState:UIControlStateNormal];
    self.finishBtn.titleLabel.font = [UIFont boldSystemFontOfSize:18]; [self.finishBtn addTarget:self action:@selector(finishTapped) forControlEvents:UIControlEventTouchUpInside];
    [self.inputRow addSubview:self.finishBtn];
    self.itemsTable = [[UITableView alloc] initWithFrame:CGRectZero style:UITableViewStylePlain];
    self.itemsTable.dataSource = self; self.itemsTable.delegate = self; self.itemsTable.rowHeight = 72;
    [self.detail addSubview:self.itemsTable];
    self.empty = [self label:20 bold:NO]; self.empty.textColor = [UIColor grayColor]; self.empty.textAlignment = UITextAlignmentCenter;
    self.empty.text = @"Выберите заказ слева"; self.empty.numberOfLines = 3;
    self.banner = [[UILabel alloc] init]; self.banner.backgroundColor = [UIColor colorWithRed:0.75 green:0.15 blue:0.1 alpha:1]; self.banner.textColor = [UIColor whiteColor];
    self.banner.font = [UIFont boldSystemFontOfSize:14]; self.banner.textAlignment = UITextAlignmentCenter; self.banner.hidden = YES; [self.view addSubview:self.banner];
    [self showOrder];
}

- (UILabel *)label:(CGFloat)sz bold:(BOOL)b {
    UILabel *l = [[UILabel alloc] init]; l.backgroundColor = [UIColor clearColor];
    l.font = b ? [UIFont boldSystemFontOfSize:sz] : [UIFont systemFontOfSize:sz]; [self.detail addSubview:l]; return l;
}

- (void)viewDidAppear:(BOOL)animated {
    [super viewDidAppear:animated];
    if (![BPApi configured]) [self showConnect]; else [self reload];
    [self.timer invalidate];
    self.timer = [NSTimer scheduledTimerWithTimeInterval:6 target:self selector:@selector(tick) userInfo:nil repeats:YES];
}
- (void)viewDidDisappear:(BOOL)animated { [super viewDidDisappear:animated]; [self.timer invalidate]; self.timer = nil; }
- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }
- (void)willAnimateRotationToInterfaceOrientation:(UIInterfaceOrientation)o duration:(NSTimeInterval)d { [self.view setNeedsLayout]; }

- (void)viewWillLayoutSubviews {
    CGRect b = self.view.bounds; CGFloat top = self.errText ? 26 : 0;
    CGFloat lw = 330;
    self.banner.frame = CGRectMake(0, 0, b.size.width, 26); self.banner.hidden = !self.errText; self.banner.text = self.errText;
    self.seg.frame = CGRectMake(10, top + 8, lw - 20, 30);
    self.ordersTable.frame = CGRectMake(0, top + 46, lw, b.size.height - top - 46);
    self.detail.frame = CGRectMake(lw, top, b.size.width - lw, b.size.height - top);
    CGFloat w = self.detail.bounds.size.width, h = self.detail.bounds.size.height;
    self.empty.frame = CGRectMake(20, h / 2 - 60, w - 40, 120);
    self.head.frame = CGRectMake(16, 10, w - 32, 28);
    self.headSub.frame = CGRectMake(16, 40, w - 32, 20);
    self.bar.frame = CGRectMake(16, 66, w - 32, 10);
    self.inputRow.frame = CGRectMake(0, 82, w, 100);
    self.hint.frame = CGRectMake(16, 0, w - 32, 38);
    self.codeField.frame = CGRectMake(16, 44, w - 16 - 16 - 260, 44);
    self.markBtn.frame = CGRectMake(w - 16 - 250, 44, 120, 44);
    self.finishBtn.frame = CGRectMake(w - 16 - 120, 44, 120, 44);
    self.itemsTable.frame = CGRectMake(0, 188, w, h - 188);
    // при показе клавиатуры внизу ничего нужного нет: поле ввода выше списка книг
}

#pragma mark - данные

- (void)setErr:(NSString *)e { if (![(e ?: @"") isEqualToString:(self.errText ?: @"")]) { self.errText = e; [self.view setNeedsLayout]; } }
- (void)tick { if (![self.codeField isFirstResponder]) [self reload]; }
- (void)filterChanged { self.filter = @[@"wait", @"packed", @"all"][self.seg.selectedSegmentIndex]; [self reload]; }

- (void)reload {
    if (![BPApi configured]) return;
    [BPApi get:[@"/api/orders?status=" stringByAppendingString:self.filter] done:^(NSDictionary *j, NSString *err) {
        if (!j) { [self setErr:err]; return; }
        [self setErr:nil];
        self.orders = [j objectForKey:@"orders"] ?: @[];
        self.counts = [j objectForKey:@"counts"] ?: @{};
        [self.seg setTitle:[NSString stringWithFormat:@"Ждут %@", BPNum([self.counts objectForKey:@"wait"])] forSegmentAtIndex:0];
        [self.seg setTitle:[NSString stringWithFormat:@"Упаковано %@", BPNum([self.counts objectForKey:@"packed"])] forSegmentAtIndex:1];
        [self.ordersTable reloadData];
        [self selectCurrentRow];
    }];
    if (self.openId) [self reloadOrder];
}
- (void)reloadOrder {
    if (!self.openId) return;
    NSInteger want = self.openId;
    [BPApi get:[NSString stringWithFormat:@"/api/orders/%ld", (long)want] done:^(NSDictionary *j, NSString *err) {
        if (!j) { [self setErr:err]; return; }
        if (want != self.openId) return;
        self.order = [j objectForKey:@"order"]; [self showOrder];
    }];
}
- (void)selectCurrentRow {
    for (NSUInteger i = 0; i < [self.orders count]; i++)
        if ([[[self.orders objectAtIndex:i] objectForKey:@"id"] integerValue] == self.openId) {
            [self.ordersTable selectRowAtIndexPath:[NSIndexPath indexPathForRow:i inSection:0] animated:NO scrollPosition:UITableViewScrollPositionNone]; return;
        }
}

- (NSArray *)items { return [self.order objectForKey:@"items"] ?: @[]; }
- (NSDictionary *)currentItem {
    for (NSDictionary *i in [self items]) if (![[i objectForKey:@"packed"] boolValue]) return i;
    return nil;
}

- (void)showOrder {
    BOOL has = self.order != nil;
    self.empty.hidden = has;
    self.head.hidden = self.headSub.hidden = self.bar.hidden = self.inputRow.hidden = self.itemsTable.hidden = !has;
    if (!has) return;
    NSInteger total = [[self.order objectForKey:@"total"] integerValue], done = [[self.order objectForKey:@"done"] integerValue];
    NSString *status = [self.order objectForKey:@"status"];
    self.head.text = [NSString stringWithFormat:@"%@  %@", [self.order objectForKey:@"market"], [self.order objectForKey:@"number"]];
    self.headSub.text = [NSString stringWithFormat:@"%@ · %@ · собрано %ld из %ld", BPBooks(total), BPMoney([[self.order objectForKey:@"sum"] longLongValue]), (long)done, (long)total];
    self.bar.progress = total ? (float)done / total : 0;
    BOOL wait = [status isEqualToString:@"wait"];
    self.codeField.enabled = self.markBtn.enabled = wait;
    self.finishBtn.enabled = wait && done == total;
    NSDictionary *cur = [self currentItem];
    if (!wait) self.hint.text = [status isEqualToString:@"packed"] ? @"Заказ упакован" : @"Заказ закрыт";
    else if (cur) self.hint.text = [NSString stringWithFormat:@"Следующая: %@ — «%@», полка %@", [cur objectForKey:@"author"], [cur objectForKey:@"title"], [cur objectForKey:@"place"]];
    else self.hint.text = @"Все книги пробиты — нажмите «Упаковано»";
    if (!self.hint.superview || self.hint.superview != self.inputRow) { [self.hint removeFromSuperview]; [self.inputRow addSubview:self.hint]; }
    [self.itemsTable reloadData];
    [self.view setNeedsLayout];
}

#pragma mark - таблицы

- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return t == self.ordersTable ? [self.orders count] : [[self items] count]; }

- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)p {
    if (t == self.ordersTable) {
        BPOrderCell *c = [t dequeueReusableCellWithIdentifier:@"o"];
        if (!c) c = [[BPOrderCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:@"o"];
        NSDictionary *o = [self.orders objectAtIndex:p.row];
        NSString *mk = [o objectForKey:@"market"];
        c.mk.text = mk;
        c.mk.backgroundColor = [mk isEqualToString:@"Ozon"] ? [UIColor colorWithRed:0.04 green:0.36 blue:1 alpha:1] : [mk isEqualToString:@"WB"] ? [UIColor colorWithRed:0.62 green:0.11 blue:0.57 alpha:1] : [UIColor colorWithRed:0.8 green:0.55 blue:0.05 alpha:1];
        c.num.text = [o objectForKey:@"number"]; c.when.text = [o objectForKey:@"created"];
        NSInteger total = [[o objectForKey:@"total"] integerValue], done = [[o objectForKey:@"done"] integerValue];
        NSString *st = [o objectForKey:@"status"];
        c.info.text = [NSString stringWithFormat:@"%@ · %@", BPBooks(total), [st isEqualToString:@"wait"] ? [NSString stringWithFormat:@"собрано %ld из %ld", (long)done, (long)total] : [st isEqualToString:@"packed"] ? @"упакован" : @"отменён"];
        c.bar.progress = total ? (float)done / total : 0; c.bar.hidden = ![st isEqualToString:@"wait"];
        return c;
    }
    BPItemCell *c = [t dequeueReusableCellWithIdentifier:@"i"];
    if (!c) { c = [[BPItemCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:@"i"]; c.selectionStyle = UITableViewCellSelectionStyleGray; }
    NSDictionary *i = [[self items] objectAtIndex:p.row];
    BOOL packed = [[i objectForKey:@"packed"] boolValue];
    c.cover.backgroundColor = BPColorHex([i objectForKey:@"cover"]);
    c.ttl.text = [i objectForKey:@"title"];
    c.sub.text = [NSString stringWithFormat:@"%@ · номер %@", [i objectForKey:@"author"], [i objectForKey:@"code"]];
    c.shelf.text = [i objectForKey:@"place"];
    c.tick.text = packed ? @"✔" : @"○"; c.tick.textColor = packed ? [UIColor colorWithRed:0.08 green:0.55 blue:0.2 alpha:1] : [UIColor grayColor];
    c.contentView.backgroundColor = packed ? [UIColor colorWithRed:0.93 green:0.98 blue:0.94 alpha:1] : [UIColor whiteColor];
    return c;
}

- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)p {
    if (t == self.ordersTable) {
        self.openId = [[[self.orders objectAtIndex:p.row] objectForKey:@"id"] integerValue];
        self.order = nil; [self showOrder]; [self reloadOrder];
        return;
    }
    [t deselectRowAtIndexPath:p animated:YES];
    if (![[self.order objectForKey:@"status"] isEqualToString:@"wait"]) return;
    NSDictionary *i = [[self items] objectAtIndex:p.row];
    BOOL now = ![[i objectForKey:@"packed"] boolValue];
    [BPApi post:[NSString stringWithFormat:@"/api/orders/%ld/item", (long)self.openId]
           body:@{@"item": [i objectForKey:@"id"], @"packed": [NSNumber numberWithBool:now], @"by": @"ipad"}
           done:^(NSDictionary *j, NSString *err) { if (!j) [self setErr:err]; [self reload]; }];
}

#pragma mark - действия

- (BOOL)textFieldShouldReturn:(UITextField *)f { [self markTapped]; return NO; }

- (void)markTapped {
    NSString *code = [BPApi parseCode:self.codeField.text];
    self.codeField.text = @"";
    if ([code length] == 0 || !self.openId) return;
    [BPApi post:[NSString stringWithFormat:@"/api/orders/%ld/mark", (long)self.openId] body:@{@"code": code, @"by": @"ipad"}
           done:^(NSDictionary *j, NSString *err) {
        if (!j) { [self setErr:err]; return; }
        [self setErr:nil];
        if (![[j objectForKey:@"ok"] boolValue]) {
            NSString *r = [j objectForKey:@"reason"];
            NSString *m = [r isEqualToString:@"already"] ? [NSString stringWithFormat:@"Книга %@ уже пробита", code] :
                          [r isEqualToString:@"closed"] ? @"Заказ уже закрыт" : [NSString stringWithFormat:@"Книги %@ нет в этом заказе", code];
            [[[UIAlertView alloc] initWithTitle:@"Не подходит" message:m delegate:nil cancelButtonTitle:@"Понятно" otherButtonTitles:nil] show];
        }
        [self reload];
        [self.codeField becomeFirstResponder];
    }];
}

- (void)finishTapped {
    if (!self.openId) return;
    [self.codeField resignFirstResponder];
    [BPApi post:[NSString stringWithFormat:@"/api/orders/%ld/finish", (long)self.openId] body:@{@"by": @"ipad"} done:^(NSDictionary *j, NSString *err) {
        if (!j) { [self setErr:err]; return; }
        if (![[j objectForKey:@"ok"] boolValue]) {
            [[[UIAlertView alloc] initWithTitle:@"Ещё не всё" message:@"Сначала пробейте все книги заказа" delegate:nil cancelButtonTitle:@"Понятно" otherButtonTitles:nil] show];
        } else { self.openId = 0; self.order = nil; [self showOrder]; }
        [self reload];
    }];
}

- (void)showConnect {
    BPConnectController *c = [[BPConnectController alloc] init];
    c.onDone = ^{ self.openId = 0; self.order = nil; [self showOrder]; [self reload]; };
    UINavigationController *n = [[UINavigationController alloc] initWithRootViewController:c];
    n.modalPresentationStyle = UIModalPresentationFormSheet;
    [self presentModalViewController:n animated:YES];
}
@end
