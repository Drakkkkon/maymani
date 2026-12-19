#import "MRGameController.h"
#import "MRGLView.h"
#import "MRPadView.h"
#import "MREmu.h"
#import "MRCatalog.h"
#import "MRLibrary.h"

// ---- приём команд iCade / клавиатуры (на iOS 5 клавиатура даёт только нажатия символов) ----
@interface MRKeyView : UIView <UIKeyInput>
@end
@implementation MRKeyView {
    UIView *_empty;
    unsigned _mask;
}
- (BOOL)canBecomeFirstResponder { return YES; }
- (BOOL)hasText { return NO; }
- (void)deleteBackward {}
- (UIView *)inputView { if (!_empty) _empty = [[UIView alloc] initWithFrame:CGRectZero]; return _empty; }
- (UITextAutocorrectionType)autocorrectionType { return UITextAutocorrectionTypeNo; }
- (UITextAutocapitalizationType)autocapitalizationType { return UITextAutocapitalizationTypeNone; }
- (void)insertText:(NSString *)text {
    // iCade: на каждое действие пара символов — «нажато» и «отпущено»
    static const char *dn = "wdxayuiohjkl";
    static const char *up = "eczqtfmgrnpv";
    // вверх, вправо, вниз, влево, затем кнопки 1…8 → B, A, Y, X, L, R, Select, Start
    static const int bit[12] = { 4, 7, 5, 6, 0, 8, 1, 9, 10, 11, 2, 3 };
    for (NSUInteger i = 0; i < text.length; i++) {
        unichar u = [text characterAtIndex:i];
        if (u > 127 || u == 0) continue;
        const char *p = strchr(dn, (char)u);
        if (p) { _mask |= 1u << bit[p - dn]; continue; }
        p = strchr(up, (char)u);
        if (p) _mask &= ~(1u << bit[p - up]);
    }
    [[MREmu shared] setCadeMask:_mask];
}
@end

// ---- слоты сохранений ----
@interface MRSlotsController : UITableViewController
@property (nonatomic, weak) MRGameController *owner;
@property (nonatomic, assign) BOOL saving;
@end

@interface MRGameController ()
- (void)slotChosen:(int)slot save:(BOOL)save;
- (void)menuReset;
- (void)menuExit;
- (void)applyPrefs;
- (NSDictionary *)game;
@end

@implementation MRSlotsController
@synthesize owner = _owner, saving = _saving;
- (id)init { return [super initWithStyle:UITableViewStyleGrouped]; }
- (void)viewDidLoad { [super viewDidLoad]; self.title = _saving ? @"Сохранить в слот" : @"Загрузить из слота"; self.contentSizeForViewInPopover = CGSizeMake(340, 300); }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return 4; }
- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    UITableViewCell *c = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleValue1 reuseIdentifier:nil];
    c.textLabel.text = [NSString stringWithFormat:@"Слот %d", (int)ip.row + 1];
    NSDate *d = [[MREmu shared] stateDateSlot:(int)ip.row];
    if (d) {
        NSDateFormatter *f = [[NSDateFormatter alloc] init];
        [f setDateFormat:@"dd.MM HH:mm"];
        c.detailTextLabel.text = [f stringFromDate:d];
    } else c.detailTextLabel.text = @"пусто";
    return c;
}
- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    [t deselectRowAtIndexPath:ip animated:YES];
    [_owner slotChosen:(int)ip.row save:_saving];
}
@end

// ---- меню игры ----
@interface MRMenuController : UITableViewController
@property (nonatomic, weak) MRGameController *owner;
@end

@implementation MRMenuController
@synthesize owner = _owner;
- (id)init { return [super initWithStyle:UITableViewStyleGrouped]; }
- (void)viewDidLoad { [super viewDidLoad]; self.title = @"Меню"; self.contentSizeForViewInPopover = CGSizeMake(340, 520); }
- (NSInteger)numberOfSectionsInTableView:(UITableView *)t { return 3; }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return s == 0 ? 3 : (s == 1 ? 5 : 1); }
- (NSString *)tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s { return s == 0 ? @"Состояние" : (s == 1 ? @"Игра" : nil); }

- (void)swChanged:(UISwitch *)sw {
    switch (sw.tag) {
        case 1: [MREmu shared].fastForward = sw.on; break;
        case 2: [MREmu shared].soundOn = sw.on; MRSetPref(@"sound", sw.on); break;
        case 3: MRSetPref(@"buttons", sw.on); [_owner applyPrefs]; break;
        case 4: [MRLibrary setFavorite:sw.on game:[_owner game]]; break;
    }
}
- (void)volChanged:(UISlider *)s { [MREmu shared].volume = s.value; MRSetPrefF(@"volume", s.value); }

- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    UITableViewCell *c = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:nil];
    if (ip.section == 0) {
        NSArray *t0 = [NSArray arrayWithObjects:@"Сохранить в слот", @"Загрузить из слота", @"Сбросить игру", nil];
        c.textLabel.text = [t0 objectAtIndex:ip.row];
        if (ip.row < 2) c.accessoryType = UITableViewCellAccessoryDisclosureIndicator;
    } else if (ip.section == 1) {
        c.selectionStyle = UITableViewCellSelectionStyleNone;
        NSArray *t1 = [NSArray arrayWithObjects:@"Ускорение ×2", @"Звук", @"Показывать кнопки", @"Громкость", @"В избранном", nil];
        c.textLabel.text = [t1 objectAtIndex:ip.row];
        if (ip.row == 3) {
            UISlider *s = [[UISlider alloc] initWithFrame:CGRectMake(0, 0, 140, 30)];
            s.value = [MREmu shared].volume;
            [s addTarget:self action:@selector(volChanged:) forControlEvents:UIControlEventValueChanged];
            c.accessoryView = s;
        } else {
            UISwitch *sw = [[UISwitch alloc] init];
            sw.tag = ip.row == 0 ? 1 : ip.row == 1 ? 2 : ip.row == 2 ? 3 : 4;
            sw.on = ip.row == 0 ? [MREmu shared].fastForward : ip.row == 1 ? [MREmu shared].soundOn : ip.row == 2 ? MRPref(@"buttons", YES) : [MRLibrary isFavorite:[_owner game]];
            [sw addTarget:self action:@selector(swChanged:) forControlEvents:UIControlEventValueChanged];
            c.accessoryView = sw;
        }
    } else {
        c.textLabel.text = @"Выйти из игры";
        c.textLabel.textAlignment = UITextAlignmentCenter;
        c.textLabel.textColor = [UIColor colorWithRed:0.8f green:0.1f blue:0.1f alpha:1];
        c.textLabel.font = [UIFont boldSystemFontOfSize:18];
    }
    return c;
}

- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    [t deselectRowAtIndexPath:ip animated:YES];
    if (ip.section == 0 && ip.row < 2) {
        MRSlotsController *sc = [[MRSlotsController alloc] init];
        sc.owner = _owner; sc.saving = (ip.row == 0);
        [self.navigationController pushViewController:sc animated:YES];
    } else if (ip.section == 0) [_owner menuReset];
    else if (ip.section == 2) [_owner menuExit];
}
@end

// ---- экран игры ----
@implementation MRGameController {
    NSDictionary *_game;
    MRGLView *_gl;
    MRPadView *_pad;
    MRKeyView *_keys;
    UINavigationBar *_bar;
    UIPopoverController *_pop;
    UIActivityIndicatorView *_spin;
    UILabel *_msg;
    BOOL _started, _statusWasHidden;
}

- (id)initWithGame:(NSDictionary *)game {
    if ((self = [super initWithNibName:nil bundle:nil])) {
        _game = game;
        self.modalPresentationStyle = UIModalPresentationFullScreen;
        self.modalTransitionStyle = UIModalTransitionStyleCrossDissolve;
    }
    return self;
}
- (NSDictionary *)game { return _game; }

- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }

- (void)loadView {
    UIView *v = [[UIView alloc] initWithFrame:[[UIScreen mainScreen] bounds]];
    v.backgroundColor = [UIColor blackColor];
    self.view = v;
    _gl = [[MRGLView alloc] initWithFrame:v.bounds];
    [v addSubview:_gl];
    _pad = [[MRPadView alloc] initWithFrame:v.bounds];
    NSDictionary *c = [MRCatalog consoleForKey:[_game objectForKey:@"console"]];
    _pad.layout = [c objectForKey:@"layout"];
    [v addSubview:_pad];
    _keys = [[MRKeyView alloc] initWithFrame:CGRectMake(0, 0, 1, 1)];
    [v addSubview:_keys];

    _bar = [[UINavigationBar alloc] initWithFrame:CGRectMake(0, 0, v.bounds.size.width, 44)];
    _bar.barStyle = UIBarStyleBlack;
    _bar.translucent = YES;
    _bar.autoresizingMask = UIViewAutoresizingFlexibleWidth;
    UINavigationItem *it = [[UINavigationItem alloc] initWithTitle:[_game objectForKey:@"name"]];
    it.leftBarButtonItem = [[UIBarButtonItem alloc] initWithTitle:@"‹ Библиотека" style:UIBarButtonItemStyleBordered target:self action:@selector(menuExit)];
    it.rightBarButtonItem = [[UIBarButtonItem alloc] initWithTitle:@"Меню" style:UIBarButtonItemStyleBordered target:self action:@selector(showMenu:)];
    [_bar pushNavigationItem:it animated:NO];
    [v addSubview:_bar];

    _spin = [[UIActivityIndicatorView alloc] initWithActivityIndicatorStyle:UIActivityIndicatorViewStyleWhiteLarge];
    _spin.center = CGPointMake(v.bounds.size.width / 2, v.bounds.size.height / 2);
    _spin.autoresizingMask = UIViewAutoresizingFlexibleLeftMargin | UIViewAutoresizingFlexibleRightMargin | UIViewAutoresizingFlexibleTopMargin | UIViewAutoresizingFlexibleBottomMargin;
    [_spin startAnimating];
    [v addSubview:_spin];
}

- (void)viewDidLayoutSubviews {
    CGRect b = self.view.bounds;
    _bar.frame = CGRectMake(0, 0, b.size.width, 44);
    BOOL land = b.size.width > b.size.height;
    if (land) {
        _gl.frame = b;
        _pad.frame = b;
        _pad.padArea = b;
    } else {
        float asp = [MREmu shared].running ? [MREmu shared].aspect : 4.0f / 3.0f;
        if (asp < 0.5f) asp = 4.0f / 3.0f;
        float h = b.size.width / asp;
        _gl.frame = CGRectMake(0, 44, b.size.width, h);
        _pad.frame = b;
        _pad.padArea = CGRectMake(0, 44 + h, b.size.width, b.size.height - 44 - h);
    }
    _pad.opacity = MRPrefF(@"padopacity", 0.55f);
}

- (void)applyPrefs {
    _pad.hidden = !MRPref(@"buttons", YES);
    _gl.smooth = MRPref(@"smooth", YES);
    [MREmu shared].soundOn = MRPref(@"sound", YES);
    [MREmu shared].volume = MRPrefF(@"volume", 1.0f);
}

- (void)viewDidAppear:(BOOL)animated {
    [super viewDidAppear:animated];
    _statusWasHidden = [UIApplication sharedApplication].statusBarHidden;
    [[UIApplication sharedApplication] setStatusBarHidden:YES withAnimation:UIStatusBarAnimationFade];
    [[UIApplication sharedApplication] setIdleTimerDisabled:YES];
    if (_started) return;
    _started = YES;
    [self performSelector:@selector(startGame) withObject:nil afterDelay:0.15];
}

- (void)startGame {
    NSString *con = [_game objectForKey:@"console"];
    NSString *cid = [MRCatalog selectedCoreIdForConsole:con];
    BOOL ok = cid && [[MREmu shared] startGameAtPath:[_game objectForKey:@"path"] coreId:cid];
    [_spin stopAnimating];
    [_spin removeFromSuperview];
    if (!ok) {
        NSString *e = cid ? [MREmu shared].error : @"Для этой консоли нет ядра";
        UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Игра не запустилась" message:e ? e : @"Неизвестная ошибка"
                                                   delegate:self cancelButtonTitle:@"OK" otherButtonTitles:nil];
        [a show];
        return;
    }
    [MRLibrary addRecent:_game];
    [self applyPrefs];
    [self.view setNeedsLayout];
    [_gl startDisplay];
    [_keys becomeFirstResponder];
}

- (void)alertView:(UIAlertView *)a didDismissWithButtonIndex:(NSInteger)i { [self leave]; }

- (void)showMenu:(id)sender {
    if (_pop) { [_pop dismissPopoverAnimated:YES]; _pop = nil; return; }
    MRMenuController *m = [[MRMenuController alloc] init];
    m.owner = self;
    UINavigationController *nav = [[UINavigationController alloc] initWithRootViewController:m];
    _pop = [[UIPopoverController alloc] initWithContentViewController:nav];
    _pop.delegate = (id<UIPopoverControllerDelegate>)self;
    _pop.popoverContentSize = CGSizeMake(340, 520);
    [_pop presentPopoverFromBarButtonItem:_bar.topItem.rightBarButtonItem permittedArrowDirections:UIPopoverArrowDirectionUp animated:YES];
}
- (void)popoverControllerDidDismissPopover:(UIPopoverController *)p { _pop = nil; [_keys becomeFirstResponder]; }
- (void)closeMenu { [_pop dismissPopoverAnimated:YES]; _pop = nil; [_keys becomeFirstResponder]; }

- (void)slotChosen:(int)slot save:(BOOL)save {
    BOOL ok = save ? [[MREmu shared] saveStateSlot:slot] : [[MREmu shared] loadStateSlot:slot];
    [self closeMenu];
    if (!ok) {
        UIAlertView *a = [[UIAlertView alloc] initWithTitle:save ? @"Не удалось сохранить" : @"Не удалось загрузить"
            message:save ? @"Это ядро не умеет быстрые сохранения." : @"В этом слоте ничего нет или сохранение от другого ядра."
            delegate:nil cancelButtonTitle:@"OK" otherButtonTitles:nil];
        [a show];
    }
}
- (void)menuReset { [[MREmu shared] reset]; [self closeMenu]; }
- (void)menuExit { [self closeMenu]; [self leave]; }

- (void)leave {
    [_gl stopDisplay];
    [[MREmu shared] stop];
    [[UIApplication sharedApplication] setIdleTimerDisabled:NO];
    [[UIApplication sharedApplication] setStatusBarHidden:_statusWasHidden withAnimation:UIStatusBarAnimationFade];
    [self dismissModalViewControllerAnimated:YES];
}

- (void)viewWillDisappear:(BOOL)animated { [super viewWillDisappear:animated]; [_gl stopDisplay]; }
@end
