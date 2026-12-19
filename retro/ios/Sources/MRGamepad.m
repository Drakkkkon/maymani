#import "MRGamepad.h"
#import "MRKeyView.h"
#import "MRCatalog.h"
#import "MRPanels.h"

// ---------- тексты ----------
static NSString *TextIcade(void) {
    return @"РЕЖИМ iCade — основной способ\n\n"
    @"На iOS 5 работают только те геймпады, которые умеют притворяться клавиатурой. "
    @"Такой режим называется iCade (иногда «Keyboard mode»). Программа понимает его целиком: "
    @"крестик, 8 кнопок.\n\n"
    @"1. На геймпаде включите режим iCade. Как именно — зависит от модели (у одних это комбинация кнопок "
    @"при включении, у других переключатель). Ищите в инструкции слово «iCade» или «keyboard».\n"
    @"2. Настройки iPad → Bluetooth → включить.\n"
    @"3. Переведите геймпад в режим сопряжения (мигает индикатор) и выберите его в списке «Устройства».\n"
    @"4. Вернитесь сюда и откройте «Проверить геймпад»: кнопки на экране должны загораться.\n\n"
    @"Если геймпад не появляется в списке Bluetooth — он не в режиме iCade или вообще не поддерживает его.";
}
static NSString *TextKeyboard(void) {
    return @"BLUETOOTH-КЛАВИАТУРА\n\n"
    @"Обычная клавиатура на iOS 5 присылает только символы и не сообщает, когда клавишу отпустили. "
    @"Поэтому управлять играми ею нельзя — это только для ввода текста (например, поиска игры).\n\n"
    @"Если очень нужна клавиатура, купите iCade-совместимый геймпад или пользуйтесь экранными кнопками.";
}
static NSString *TextNo(void) {
    return @"ЧТО НА iPad 1 НЕ РАБОТАЕТ\n\n"
    @"• Геймпады Xbox, PlayStation, Switch Pro по Bluetooth в обычном режиме: iOS 5 не умеет работать с HID-геймпадами.\n"
    @"• Геймпады MFi («Made for iPhone»): поддержку добавили только в iOS 7.\n"
    @"• Проводные геймпады по USB: у iPad 1 нет USB-входа для них.\n"
    @"• Геймпады, которые умеют только «режим Android»: они тоже не подойдут.\n\n"
    @"Если ваш геймпад умеет «режим iCade» — подключайте так. Если нет, остаются экранные кнопки.";
}
static NSString *TextJb(void) {
    return @"С ДЖЕЙЛБРЕЙКОМ (не проверено)\n\n"
    @"В Cydia есть твики, которые добавляют в iOS поддержку геймпадов, например BTstack (для некоторых геймпадов, включая Wii Remote и DualShock 3). "
    @"Но эта программа читает только режим iCade, поэтому такие геймпады она пока не увидит: нужна отдельная доработка, "
    @"и сделать её можно только на самом устройстве.";
}

// ---------- проверка ----------
@interface MRPadTestView : UIView
@property (nonatomic, assign) unsigned mask;
@end
@implementation MRPadTestView
@synthesize mask = _mask;
- (void)setMask:(unsigned)m { _mask = m; [self setNeedsDisplay]; }
- (void)fillRound:(CGRect)r bit:(int)bit label:(NSString *)txt radius:(CGFloat)rad {
    CGContextRef c = UIGraphicsGetCurrentContext();
    BOOL on = (_mask >> bit) & 1;
    UIColor *fill = on ? [UIColor colorWithRed:0.20f green:0.52f blue:0.95f alpha:1] : [UIColor colorWithWhite:0.80f alpha:1];
    UIBezierPath *p = [UIBezierPath bezierPathWithRoundedRect:r cornerRadius:rad];
    [fill setFill]; [p fill];
    CGContextSetStrokeColorWithColor(c, [UIColor colorWithWhite:0.45f alpha:1].CGColor);
    CGContextSetLineWidth(c, 1);
    [p stroke];
    if (txt) {
        [on ? [UIColor whiteColor] : [UIColor darkGrayColor] set];
        UIFont *f = [UIFont boldSystemFontOfSize:rad > 12 ? 20 : 13];
        CGSize s = [txt sizeWithFont:f];
        [txt drawInRect:CGRectMake(r.origin.x, r.origin.y + (r.size.height - s.height) / 2, r.size.width, s.height) withFont:f lineBreakMode:UILineBreakModeClip alignment:UITextAlignmentCenter];
    }
}
- (void)drawRect:(CGRect)rect {
    CGFloat w = self.bounds.size.width, h = self.bounds.size.height;
    CGFloat u = MIN(w / 7.0f, h / 3.2f);               // единица размера
    CGFloat cx = w / 2, cy = h / 2 + u * 0.1f;
    CGFloat dx = cx - u * 2.5f, dy = cy;               // центр крестика
    CGFloat bx = cx + u * 2.5f, by = cy;               // центр кнопок
    // L и R
    [self fillRound:CGRectMake(dx - u * 0.9f, cy - u * 1.55f, u * 1.8f, u * 0.55f) bit:10 label:@"L" radius:8];
    [self fillRound:CGRectMake(bx - u * 0.9f, cy - u * 1.55f, u * 1.8f, u * 0.55f) bit:11 label:@"R" radius:8];
    // крестик
    CGFloat a = u * 0.5f;
    [self fillRound:CGRectMake(dx - a, dy - u * 1.5f, a * 2, u * 1.1f) bit:4 label:nil radius:6];
    [self fillRound:CGRectMake(dx - a, dy + u * 0.4f, a * 2, u * 1.1f) bit:5 label:nil radius:6];
    [self fillRound:CGRectMake(dx - u * 1.5f, dy - a, u * 1.1f, a * 2) bit:6 label:nil radius:6];
    [self fillRound:CGRectMake(dx + u * 0.4f, dy - a, u * 1.1f, a * 2) bit:7 label:nil radius:6];
    // кнопки: Y слева, A справа, X сверху, B снизу
    CGFloat r = u * 0.55f;
    [self fillRound:CGRectMake(bx - u * 1.35f - r, by - r, r * 2, r * 2) bit:1 label:@"Y" radius:r];
    [self fillRound:CGRectMake(bx + u * 1.35f - r, by - r, r * 2, r * 2) bit:8 label:@"A" radius:r];
    [self fillRound:CGRectMake(bx - r, by - u * 1.35f - r * 0.6f, r * 2, r * 2) bit:9 label:@"X" radius:r];
    [self fillRound:CGRectMake(bx - r, by + u * 0.75f, r * 2, r * 2) bit:0 label:@"B" radius:r];
    // Select и Start
    [self fillRound:CGRectMake(cx - u * 1.1f, cy + u * 0.8f, u * 1.0f, u * 0.4f) bit:2 label:@"Select" radius:6];
    [self fillRound:CGRectMake(cx + u * 0.1f, cy + u * 0.8f, u * 1.0f, u * 0.4f) bit:3 label:@"Start" radius:6];
}
@end

@implementation MRPadTestController {
    MRKeyView *_keys;
    MRPadTestView *_view;
    UILabel *_info, *_last;
    int _events;
}
- (void)viewDidLoad {
    [super viewDidLoad];
    self.title = @"Проверка геймпада";
    self.view.backgroundColor = [UIColor groupTableViewBackgroundColor];
    CGRect b = self.view.bounds;
    _view = [[MRPadTestView alloc] initWithFrame:CGRectMake(0, 20, b.size.width, MIN(b.size.height - 220, 420))];
    _view.backgroundColor = [UIColor clearColor];
    _view.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleBottomMargin;
    _view.contentMode = UIViewContentModeRedraw;
    [self.view addSubview:_view];
    _info = [[UILabel alloc] initWithFrame:CGRectMake(20, CGRectGetMaxY(_view.frame) + 10, b.size.width - 40, 90)];
    _info.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleTopMargin;
    _info.backgroundColor = [UIColor clearColor];
    _info.numberOfLines = 0;
    _info.textAlignment = UITextAlignmentCenter;
    _info.font = [UIFont systemFontOfSize:15];
    _info.textColor = [UIColor darkGrayColor];
    _info.text = @"Нажимайте кнопки на геймпаде.\nЕсли подключён в режиме iCade — они загорятся.";
    [self.view addSubview:_info];
    _last = [[UILabel alloc] initWithFrame:CGRectMake(20, CGRectGetMaxY(_info.frame) + 4, b.size.width - 40, 22)];
    _last.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleTopMargin;
    _last.backgroundColor = [UIColor clearColor];
    _last.textAlignment = UITextAlignmentCenter;
    _last.font = [UIFont fontWithName:@"Courier" size:13];
    _last.textColor = [UIColor grayColor];
    [self.view addSubview:_last];
    __weak MRPadTestController *me = self;
    _keys = [[MRKeyView alloc] initWithFrame:CGRectMake(0, 0, 1, 1)];
    _keys.forwardToEmulator = NO;
    _keys.onChange = ^(unsigned mask, NSString *chars) { [me gotMask:mask chars:chars]; };
    [self.view addSubview:_keys];
}
- (void)gotMask:(unsigned)mask chars:(NSString *)chars {
    _events++;
    _view.mask = mask;
    _info.text = mask ? @"Геймпад работает ✓" : @"Геймпад работает ✓\n(кнопки отпущены)";
    _last.text = [NSString stringWithFormat:@"получено: %@   (событий: %d)", chars, _events];
}
- (void)viewDidAppear:(BOOL)a { [super viewDidAppear:a]; [_keys becomeFirstResponder]; [self performSelector:@selector(noSignal) withObject:nil afterDelay:12]; }
- (void)noSignal {
    if (_events) return;
    _info.text = @"Пока ничего не пришло.\nГеймпад не подключён (Настройки → Bluetooth) или он не в режиме iCade.";
}
- (void)viewWillDisappear:(BOOL)a {
    [NSObject cancelPreviousPerformRequestsWithTarget:self];
    [_keys resignFirstResponder];
    [super viewWillDisappear:a];
}
@end

// ---------- экран «Геймпад» ----------
@implementation MRGamepadController
- (id)init { return [super initWithStyle:UITableViewStyleGrouped]; }
- (void)viewDidLoad { [super viewDidLoad]; self.title = @"Геймпад"; }
- (NSInteger)numberOfSectionsInTableView:(UITableView *)t { return 4; }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return s == 0 ? 2 : (s == 1 ? 1 : (s == 2 ? 4 : 12)); }
- (NSString *)tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s {
    return s == 0 ? @"Чем играть" : (s == 1 ? @"Проверка" : (s == 2 ? @"Как подключить" : @"Раскладка iCade (на геймпаде)"));
}
- (NSString *)tableView:(UITableView *)t titleForFooterInSection:(NSInteger)s {
    if (s == 0) return @"Можно играть и экранными кнопками, и геймпадом одновременно. Кнопки на экране можно скрыть: так видна вся картинка.";
    if (s == 1) return @"Покажет, что присылает геймпад. Помогает понять, в чём дело, если игра его не слышит.";
    return nil;
}
- (void)swChanged:(UISwitch *)sw { MRSetPref(@"buttons", sw.on); }
- (void)opChanged:(UISlider *)s { MRSetPrefF(@"padopacity", s.value); }
- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    UITableViewCell *c = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleValue1 reuseIdentifier:nil];
    c.selectionStyle = UITableViewCellSelectionStyleNone;
    if (ip.section == 0) {
        if (ip.row == 0) {
            c.textLabel.text = @"Экранные кнопки";
            UISwitch *sw = [[UISwitch alloc] init];
            sw.on = MRPref(@"buttons", YES);
            [sw addTarget:self action:@selector(swChanged:) forControlEvents:UIControlEventValueChanged];
            c.accessoryView = sw;
        } else {
            c.textLabel.text = @"Прозрачность";
            UISlider *s = [[UISlider alloc] initWithFrame:CGRectMake(0, 0, 180, 30)];
            s.minimumValue = 0.15f; s.maximumValue = 0.95f;
            s.value = MRPrefF(@"padopacity", 0.55f);
            [s addTarget:self action:@selector(opChanged:) forControlEvents:UIControlEventValueChanged];
            c.accessoryView = s;
        }
    } else if (ip.section == 1) {
        c.selectionStyle = UITableViewCellSelectionStyleBlue;
        c.accessoryType = UITableViewCellAccessoryDisclosureIndicator;
        c.textLabel.text = @"Проверить геймпад";
    } else if (ip.section == 2) {
        c.selectionStyle = UITableViewCellSelectionStyleBlue;
        c.accessoryType = UITableViewCellAccessoryDisclosureIndicator;
        NSArray *n = [NSArray arrayWithObjects:@"Режим iCade (основной)", @"Bluetooth-клавиатура", @"Что не работает на iPad 1", @"С джейлбрейком", nil];
        c.textLabel.text = [n objectAtIndex:ip.row];
    } else {
        // порядок: крестик, затем кнопки 1…8 → B A Y X L R Select Start
        static const char *names[12] = { "Вверх", "Вправо", "Вниз", "Влево", "Кнопка 1 → B", "Кнопка 2 → A", "Кнопка 3 → Y", "Кнопка 4 → X", "Кнопка 5 → L", "Кнопка 6 → R", "Кнопка 7 → Select", "Кнопка 8 → Start" };
        static const char *dn = "wdxayuiohjkl", *up = "eczqtfmgrnpv";
        c.textLabel.text = [NSString stringWithUTF8String:names[ip.row]];
        c.textLabel.font = [UIFont systemFontOfSize:15];
        c.detailTextLabel.text = [NSString stringWithFormat:@"%c / %c", dn[ip.row] - 32, up[ip.row] - 32];
    }
    return c;
}
- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    [t deselectRowAtIndexPath:ip animated:YES];
    if (ip.section == 1) { [self.navigationController pushViewController:[[MRPadTestController alloc] init] animated:YES]; return; }
    if (ip.section != 2) return;
    NSArray *ts = [NSArray arrayWithObjects:@"Режим iCade", @"Bluetooth-клавиатура", @"Что не работает", @"С джейлбрейком", nil];
    NSArray *tx = [NSArray arrayWithObjects:TextIcade(), TextKeyboard(), TextNo(), TextJb(), nil];
    NSString *txt = [tx objectAtIndex:ip.row];
    [self.navigationController pushViewController:[[MRTextController alloc] initWithTitle:[ts objectAtIndex:ip.row] text:txt] animated:YES];
}
@end
