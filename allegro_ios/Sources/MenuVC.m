#import "MenuVC.h"
#import "Crash.h"
#import "GameVC.h"

static UIImage *StarStrip(int n) {
    static NSMutableDictionary *cache = nil;
    if (!cache) cache = [NSMutableDictionary dictionary];
    NSNumber *k = [NSNumber numberWithInt:n];
    UIImage *im = [cache objectForKey:k];
    if (im) return im;
    im = AGImage(CGSizeMake(5 * 20, 20), ^(CGContextRef c) {
        for (int i = 0; i < 5; i++) [AGStar(18, i < n) drawAtPoint:CGPointMake(i * 20 + 1, 1)];
    });
    [cache setObject:im forKey:k];
    return im;
}

static UIImage *NavBarImage(CGFloat w) {
    return AGImage(CGSizeMake(w, 44), ^(CGContextRef c) {
        const CGFloat loc[3] = {0, 0.5, 1};
        AGGrad(c, CGRectMake(0, 0, w, 44), [NSArray arrayWithObjects:
            [UIColor colorWithRed:0.72 green:0.78 blue:0.87 alpha:1], [UIColor colorWithRed:0.52 green:0.62 blue:0.77 alpha:1],
            [UIColor colorWithRed:0.44 green:0.55 blue:0.72 alpha:1], nil], loc);
        AGGrad(c, CGRectMake(0, 22, w, 22), [NSArray arrayWithObjects:[UIColor colorWithWhite:0 alpha:0.06], [UIColor colorWithWhite:0 alpha:0.10], nil], loc);
        CGContextSetFillColorWithColor(c, [UIColor colorWithRed:0.20 green:0.26 blue:0.38 alpha:1].CGColor);
        CGContextFillRect(c, CGRectMake(0, 43, w, 1));
    });
}

#pragma mark - ячейки

@interface ComposerCell : UITableViewCell {
@public
    UIImageView *pic;
    UILabel *name, *sub;
}
@end
@implementation ComposerCell
- (id)initWithStyle:(UITableViewCellStyle)s reuseIdentifier:(NSString *)r {
    if ((self = [super initWithStyle:s reuseIdentifier:r])) {
        pic = [[UIImageView alloc] initWithFrame:CGRectMake(8, 7, 42, 42)];
        [self.contentView addSubview:pic];
        name = [[UILabel alloc] initWithFrame:CGRectMake(60, 8, 190, 22)];
        name.font = [UIFont boldSystemFontOfSize:16];
        name.backgroundColor = [UIColor clearColor];
        name.highlightedTextColor = [UIColor whiteColor];
        name.adjustsFontSizeToFitWidth = YES;
        name.minimumFontSize = 12;
        [self.contentView addSubview:name];
        sub = [[UILabel alloc] initWithFrame:CGRectMake(60, 30, 190, 18)];
        sub.font = [UIFont systemFontOfSize:13];
        sub.textColor = [UIColor grayColor];
        sub.backgroundColor = [UIColor clearColor];
        sub.highlightedTextColor = [UIColor colorWithWhite:0.92 alpha:1];
        [self.contentView addSubview:sub];
        self.accessoryType = UITableViewCellAccessoryNone;
    }
    return self;
}
@end

@interface PieceCell : UITableViewCell {
@public
    UIImageView *dot, *stars;
    UILabel *name, *sub;
    UIButton *pbtn;
}
@end
@implementation PieceCell
- (id)initWithStyle:(UITableViewCellStyle)s reuseIdentifier:(NSString *)r {
    if ((self = [super initWithStyle:s reuseIdentifier:r])) {
        dot = [[UIImageView alloc] initWithImage:AGPlayDot(34)];
        dot.frame = CGRectMake(12, 11, 34, 34);
        [self.contentView addSubview:dot];
        pbtn = [UIButton buttonWithType:UIButtonTypeCustom];
        pbtn.frame = CGRectMake(0, 0, 56, 56);
        [self.contentView addSubview:pbtn];
        name = [[UILabel alloc] initWithFrame:CGRectMake(58, 6, 470, 24)];
        name.font = [UIFont boldSystemFontOfSize:18];
        name.backgroundColor = [UIColor clearColor];
        name.highlightedTextColor = [UIColor whiteColor];
        [self.contentView addSubview:name];
        sub = [[UILabel alloc] initWithFrame:CGRectMake(58, 31, 470, 18)];
        sub.font = [UIFont systemFontOfSize:13];
        sub.textColor = [UIColor grayColor];
        sub.backgroundColor = [UIColor clearColor];
        sub.highlightedTextColor = [UIColor colorWithWhite:0.92 alpha:1];
        [self.contentView addSubview:sub];
        stars = [[UIImageView alloc] initWithFrame:CGRectMake(560, 18, 100, 20)];
        [self.contentView addSubview:stars];
    }
    return self;
}
@end

#pragma mark - меню

@interface MenuVC () {
    UITableView *composerTable, *pieceTable;
    UIImageView *bigPortrait;
    UILabel *headName, *headSub;
    UISegmentedControl *diffSeg, *speedSeg;
    NSInteger selC, selT;
    NSMutableDictionary *portraits;
    UIView *settingsView;
    UILabel *latLbl;
    UIStepper *latStep;
    AVAudioPlayer *prevPlayer;
    NSInteger prevTid;
    NSTimer *prevTimer;
}
@end

@implementation MenuVC

- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return UIInterfaceOrientationIsLandscape(o); }

- (NSArray *)composers { return [AGCatalog shared].composers; }

- (UIImage *)portraitFor:(NSInteger)ci size:(CGFloat)d {
    NSString *key = [NSString stringWithFormat:@"%d.%d", (int)ci, (int)d];
    UIImage *im = [portraits objectForKey:key];
    if (im) return im;
    NSDictionary *c = [[self composers] objectAtIndex:ci];
    NSString *p = [c objectForKey:@"portrait"];
    UIImage *src = [p length] ? [UIImage imageWithContentsOfFile:[AGCatalog dataPath:[NSString stringWithFormat:@"portraits/%@.png", p]]] : nil;
    NSArray *w = [[c objectForKey:@"name"] componentsSeparatedByString:@" "];
    NSString *ini = [[w lastObject] substringToIndex:1];
    im = AGRoundedPortrait(src, d, ini);
    [portraits setObject:im forKey:key];
    return im;
}

- (UILabel *)label:(CGRect)f size:(CGFloat)sz bold:(BOOL)b color:(UIColor *)c align:(UITextAlignment)a {
    UILabel *l = [[UILabel alloc] initWithFrame:f];
    l.backgroundColor = [UIColor clearColor];
    l.font = b ? [UIFont boldSystemFontOfSize:sz] : [UIFont systemFontOfSize:sz];
    l.textColor = c;
    l.textAlignment = a;
    return l;
}

- (UIView *)roundBox:(CGRect)f {
    UIView *v = [[UIView alloc] initWithFrame:f];
    v.backgroundColor = [UIColor whiteColor];
    v.layer.cornerRadius = 10;
    v.layer.masksToBounds = YES;
    v.layer.borderColor = [UIColor colorWithWhite:0.55 alpha:1].CGColor;
    v.layer.borderWidth = 1;
    return v;
}

- (void)loadView {
    portraits = [NSMutableDictionary dictionary];
    UIView *root = [[UIView alloc] initWithFrame:CGRectMake(0, 0, AG_W, AG_H)];
    root.backgroundColor = AGLinen();
    self.view = root;

    // левая панель
    UIView *left = [[UIView alloc] initWithFrame:CGRectMake(0, 0, 300, AG_H)];
    left.backgroundColor = AGDarkLinen();
    [root addSubview:left];
    UIImageView *lnav = [[UIImageView alloc] initWithImage:NavBarImage(300)];
    [left addSubview:lnav];
    UILabel *lt = [self label:CGRectMake(0, 0, 300, 44) size:20 bold:YES color:[UIColor whiteColor] align:UITextAlignmentCenter];
    lt.text = @"Композиторы";
    lt.shadowColor = [UIColor colorWithWhite:0 alpha:0.5]; lt.shadowOffset = CGSizeMake(0, -1);
    [left addSubview:lt];
    UIView *lbox = [self roundBox:CGRectMake(10, 54, 280, AG_H - 64)];
    [left addSubview:lbox];
    composerTable = [[UITableView alloc] initWithFrame:lbox.bounds style:UITableViewStylePlain];
    composerTable.rowHeight = 56;
    composerTable.dataSource = self; composerTable.delegate = self;
    [lbox addSubview:composerTable];

    // правая панель
    UIImageView *rnav = [[UIImageView alloc] initWithImage:NavBarImage(AG_W - 300)];
    rnav.frame = CGRectMake(300, 0, AG_W - 300, 44);
    [root addSubview:rnav];
    UILabel *rt = [self label:CGRectMake(300, 0, AG_W - 300, 44) size:20 bold:YES color:[UIColor whiteColor] align:UITextAlignmentCenter];
    rt.text = @"Аллегро";
    rt.shadowColor = [UIColor colorWithWhite:0 alpha:0.5]; rt.shadowOffset = CGSizeMake(0, -1);
    [root addSubview:rt];
    UIButton *sb = [UIButton buttonWithType:UIButtonTypeCustom];
    sb.frame = CGRectMake(AG_W - 112, 7, 100, 30);
    [sb setBackgroundImage:AGGlossButton(CGSizeMake(100, 30), 6, [UIColor colorWithRed:0.76 green:0.82 blue:0.90 alpha:1], [UIColor colorWithRed:0.50 green:0.60 blue:0.76 alpha:1]) forState:UIControlStateNormal];
    [sb setTitle:@"Настройки" forState:UIControlStateNormal];
    [sb setTitleColor:[UIColor whiteColor] forState:UIControlStateNormal];
    sb.titleLabel.font = [UIFont boldSystemFontOfSize:13];
    sb.titleLabel.shadowOffset = CGSizeMake(0, -1);
    [sb setTitleShadowColor:[UIColor colorWithWhite:0 alpha:0.45] forState:UIControlStateNormal];
    [sb addTarget:self action:@selector(showSettings) forControlEvents:UIControlEventTouchUpInside];
    [root addSubview:sb];

    bigPortrait = [[UIImageView alloc] initWithFrame:CGRectMake(320, 60, 104, 104)];
    [root addSubview:bigPortrait];
    headName = [self label:CGRectMake(442, 80, 560, 36) size:30 bold:YES color:[UIColor colorWithRed:0.16 green:0.18 blue:0.25 alpha:1] align:UITextAlignmentLeft];
    headName.adjustsFontSizeToFitWidth = YES; headName.minimumFontSize = 18;
    headName.shadowColor = [UIColor colorWithWhite:1 alpha:0.7]; headName.shadowOffset = CGSizeMake(0, 1);
    [root addSubview:headName];
    headSub = [self label:CGRectMake(442, 120, 560, 20) size:14 bold:NO color:[UIColor colorWithWhite:0.4 alpha:1] align:UITextAlignmentLeft];
    [root addSubview:headSub];

    UIView *pbox = [self roundBox:CGRectMake(320, 176, 684, 336)];
    [root addSubview:pbox];
    pieceTable = [[UITableView alloc] initWithFrame:pbox.bounds style:UITableViewStylePlain];
    pieceTable.rowHeight = 56;
    pieceTable.dataSource = self; pieceTable.delegate = self;
    [pbox addSubview:pieceTable];

    UILabel *gl = [self label:CGRectMake(332, 522, 300, 18) size:13 bold:YES color:[UIColor colorWithRed:0.30 green:0.34 blue:0.44 alpha:1] align:UITextAlignmentLeft];
    gl.text = @"ИГРА";
    gl.shadowColor = [UIColor colorWithWhite:1 alpha:0.7]; gl.shadowOffset = CGSizeMake(0, 1);
    [root addSubview:gl];
    UIView *sbox = [self roundBox:CGRectMake(320, 544, 684, 100)];
    [root addSubview:sbox];
    UIView *sep = [[UIView alloc] initWithFrame:CGRectMake(0, 49, 684, 1)];
    sep.backgroundColor = [UIColor colorWithWhite:0.82 alpha:1];
    [sbox addSubview:sep];
    UILabel *dl = [self label:CGRectMake(16, 13, 200, 24) size:18 bold:YES color:[UIColor blackColor] align:UITextAlignmentLeft];
    dl.text = @"Сложность";
    [sbox addSubview:dl];
    UILabel *spl = [self label:CGRectMake(16, 63, 200, 24) size:18 bold:YES color:[UIColor blackColor] align:UITextAlignmentLeft];
    spl.text = @"Скорость";
    [sbox addSubview:spl];
    diffSeg = [[UISegmentedControl alloc] initWithItems:[NSArray arrayWithObjects:@"Лайт", @"Нормал", @"Техника", nil]];
    diffSeg.segmentedControlStyle = UISegmentedControlStyleBar;
    diffSeg.tintColor = [UIColor colorWithRed:0.22 green:0.32 blue:0.52 alpha:1];
    diffSeg.frame = CGRectMake(684 - 16 - 270, 9, 270, 32);
    [diffSeg addTarget:self action:@selector(optChanged) forControlEvents:UIControlEventValueChanged];
    [sbox addSubview:diffSeg];
    speedSeg = [[UISegmentedControl alloc] initWithItems:[NSArray arrayWithObjects:@"1", @"2", @"3", nil]];
    speedSeg.segmentedControlStyle = UISegmentedControlStyleBar;
    speedSeg.tintColor = [UIColor colorWithRed:0.22 green:0.32 blue:0.52 alpha:1];
    speedSeg.frame = CGRectMake(684 - 16 - 150, 59, 150, 32);
    [speedSeg addTarget:self action:@selector(optChanged) forControlEvents:UIControlEventValueChanged];
    [sbox addSubview:speedSeg];

    UIButton *play = [UIButton buttonWithType:UIButtonTypeCustom];
    play.frame = CGRectMake(320, 662, 684, 58);
    [play setBackgroundImage:AGGlossButton(CGSizeMake(684, 58), 10, [UIColor colorWithRed:0.45 green:0.68 blue:0.95 alpha:1], [UIColor colorWithRed:0.10 green:0.36 blue:0.78 alpha:1]) forState:UIControlStateNormal];
    [play setTitle:@"Играть" forState:UIControlStateNormal];
    [play setTitleColor:[UIColor whiteColor] forState:UIControlStateNormal];
    play.titleLabel.font = [UIFont boldSystemFontOfSize:26];
    [play setTitleShadowColor:[UIColor colorWithWhite:0 alpha:0.5] forState:UIControlStateNormal];
    play.titleLabel.shadowOffset = CGSizeMake(0, -1);
    [play addTarget:self action:@selector(playTapped) forControlEvents:UIControlEventTouchUpInside];
    [root addSubview:play];
    UILabel *foot = [self label:CGRectMake(320, 730, 684, 18) size:12 bold:NO color:[UIColor colorWithWhite:0.45 alpha:1] align:UITextAlignmentCenter];
    foot.text = [NSString stringWithFormat:@"Оригинальная запись и ноты · версия %@", MY_APP_VERSION];
    [root addSubview:foot];
}

- (void)viewDidLoad {
    [super viewDidLoad];
    NSInteger nc = [[self composers] count];
    selC = [AGStore intForKey:@"selC" def:0];
    if (selC < 0 || selC >= nc) selC = 0;
    selT = [AGStore intForKey:@"selT" def:0];
    diffSeg.selectedSegmentIndex = [AGStore intForKey:@"diff" def:1];
    speedSeg.selectedSegmentIndex = [AGStore intForKey:@"speed" def:1];
    [self selectComposer:selC reload:NO];
    [composerTable selectRowAtIndexPath:[NSIndexPath indexPathForRow:selC inSection:0] animated:NO scrollPosition:UITableViewScrollPositionMiddle];
}

- (NSArray *)tracks { return [[[self composers] objectAtIndex:selC] objectForKey:@"tracks"]; }

- (void)selectComposer:(NSInteger)ci reload:(BOOL)reload {
    selC = ci;
    NSDictionary *c = [[self composers] objectAtIndex:ci];
    NSInteger n = [[c objectForKey:@"tracks"] count];
    if (selT >= n || selT < 0 || reload) selT = 0;
    bigPortrait.image = [self portraitFor:ci size:104];
    headName.text = [c objectForKey:@"name"];
    headSub.text = [NSString stringWithFormat:@"%d %@", (int)n, AGPlural(n, @"пьеса", @"пьесы", @"пьес")];
    [pieceTable reloadData];
    [pieceTable selectRowAtIndexPath:[NSIndexPath indexPathForRow:selT inSection:0] animated:NO scrollPosition:UITableViewScrollPositionTop];
    [AGStore setInt:selC forKey:@"selC"];
    [AGStore setInt:selT forKey:@"selT"];
}

- (void)optChanged {
    [AGStore setInt:diffSeg.selectedSegmentIndex forKey:@"diff"];
    [AGStore setInt:speedSeg.selectedSegmentIndex forKey:@"speed"];
    [pieceTable reloadData];
    [pieceTable selectRowAtIndexPath:[NSIndexPath indexPathForRow:selT inSection:0] animated:NO scrollPosition:UITableViewScrollPositionNone];
}

#pragma mark таблицы

- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s {
    if (t == composerTable) return [[self composers] count];
    return [[self tracks] count];
}

- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    if (t == composerTable) {
        ComposerCell *c = (ComposerCell *)[t dequeueReusableCellWithIdentifier:@"c"];
        if (!c) c = [[ComposerCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:@"c"];
        NSDictionary *d = [[self composers] objectAtIndex:ip.row];
        NSInteger n = [[d objectForKey:@"tracks"] count];
        c->pic.image = [self portraitFor:ip.row size:42];
        c->name.text = [d objectForKey:@"name"];
        c->sub.text = [NSString stringWithFormat:@"%d %@", (int)n, AGPlural(n, @"пьеса", @"пьесы", @"пьес")];
        return c;
    }
    PieceCell *c = (PieceCell *)[t dequeueReusableCellWithIdentifier:@"p"];
    if (!c) c = [[PieceCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:@"p"];
    NSDictionary *tr = [[self tracks] objectAtIndex:ip.row];
    NSInteger tid = [[tr objectForKey:@"id"] integerValue];
    NSInteger df = diffSeg.selectedSegmentIndex;
    NSInteger acc = [AGStore bestAccFor:tid diff:df];
    c->name.text = [tr objectForKey:@"title"];
    NSString *best = acc >= 0 ? [NSString stringWithFormat:@"лучший результат %d%%", (int)acc] : @"не играли";
    c->sub.text = [NSString stringWithFormat:@"%@ · %@", AGDuration([[tr objectForKey:@"ms"] integerValue]), best];
    c->stars.image = StarStrip((int)[AGStore starsFor:tid diff:df]);
    BOOL on = (prevPlayer && prevTid == tid);
    c->dot.image = on ? AGStopDot(34) : AGPlayDot(34);
    c->pbtn.tag = ip.row;
    [c->pbtn removeTarget:nil action:NULL forControlEvents:UIControlEventTouchUpInside];
    [c->pbtn addTarget:self action:@selector(togglePreview:) forControlEvents:UIControlEventTouchUpInside];
    return c;
}

- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    if (t == composerTable) {
        if (ip.row != selC) { [self stopPreview]; [self selectComposer:ip.row reload:YES]; }
    } else {
        if (prevPlayer && prevTid != [[[[self tracks] objectAtIndex:ip.row] objectForKey:@"id"] integerValue]) [self stopPreview];
        selT = ip.row;
        [AGStore setInt:selT forKey:@"selT"];
    }
}

#pragma mark прослушивание

- (void)reloadKeepingSelection {
    [pieceTable reloadData];
    [pieceTable selectRowAtIndexPath:[NSIndexPath indexPathForRow:selT inSection:0] animated:NO scrollPosition:UITableViewScrollPositionNone];
}
- (void)stopPreview {
    [prevTimer invalidate]; prevTimer = nil;
    BOOL was = (prevPlayer != nil);
    [prevPlayer stop]; prevPlayer = nil; prevTid = -1;
    if (was) [self reloadKeepingSelection];
}
- (void)togglePreview:(UIButton *)b {
    NSArray *tr = [self tracks];
    if (b.tag < 0 || b.tag >= (NSInteger)[tr count]) return;
    NSDictionary *t = [tr objectAtIndex:b.tag];
    NSInteger tid = [[t objectForKey:@"id"] integerValue];
    if (prevPlayer && prevTid == tid) { [self stopPreview]; return; }
    [self stopPreview];
    selT = b.tag;
    [AGStore setInt:selT forKey:@"selT"];
    NSString *ap = [AGCatalog dataPath:[NSString stringWithFormat:@"audio/%d.m4a", (int)tid]];
    NSError *err = nil;
    [[AVAudioSession sharedInstance] setCategory:AVAudioSessionCategoryPlayback error:nil];
    [[AVAudioSession sharedInstance] setActive:YES error:nil];
    prevPlayer = [[AVAudioPlayer alloc] initWithContentsOfURL:[NSURL fileURLWithPath:ap] error:&err];
    if (!prevPlayer) {
        [[[UIAlertView alloc] initWithTitle:@"Не удалось воспроизвести" message:(err ? [err localizedDescription] : @"Нет звукового файла") delegate:nil cancelButtonTitle:@"Закрыть" otherButtonTitles:nil] show];
        return;
    }
    prevTid = tid;
    prevPlayer.volume = 1.0;
    [prevPlayer prepareToPlay];
    [prevPlayer play];
    prevTimer = [NSTimer scheduledTimerWithTimeInterval:30.0 target:self selector:@selector(stopPreview) userInfo:nil repeats:NO];
    [self reloadKeepingSelection];
}

#pragma mark игра

- (void)playTapped {
    [self stopPreview];
    NSArray *tr = [self tracks];
    if (selT < 0 || selT >= (NSInteger)[tr count]) return;
    NSDictionary *track = [tr objectAtIndex:selT];
    NSString *comp = [[[self composers] objectAtIndex:selC] objectForKey:@"name"];
    GameVC *g = [[GameVC alloc] initWithTrack:track composer:comp diff:diffSeg.selectedSegmentIndex speed:speedSeg.selectedSegmentIndex];
    __unsafe_unretained MenuVC *me = self;
    g.onClose = ^{
        [me->pieceTable reloadData];
        [me->pieceTable selectRowAtIndexPath:[NSIndexPath indexPathForRow:me->selT inSection:0] animated:NO scrollPosition:UITableViewScrollPositionNone];
    };
    g.modalTransitionStyle = UIModalTransitionStyleCrossDissolve;
    [self presentViewController:g animated:YES completion:nil];
}

#pragma mark настройки

- (void)showSettings {
    if (settingsView) return;
    [self stopPreview];
    settingsView = [[UIView alloc] initWithFrame:CGRectMake(0, 0, AG_W, AG_H)];
    settingsView.backgroundColor = [UIColor colorWithWhite:0 alpha:0.5];
    UIView *p = [[UIView alloc] initWithFrame:CGRectMake((AG_W - 520) / 2, 170, 520, 380)];
    p.backgroundColor = [UIColor colorWithRed:0.93 green:0.93 blue:0.95 alpha:1];
    p.layer.cornerRadius = 12; p.layer.borderColor = [UIColor whiteColor].CGColor; p.layer.borderWidth = 2;
    p.layer.masksToBounds = YES;
    [settingsView addSubview:p];
    UIImageView *nb = [[UIImageView alloc] initWithImage:NavBarImage(520)];
    [p addSubview:nb];
    UILabel *t = [self label:CGRectMake(0, 0, 520, 44) size:20 bold:YES color:[UIColor whiteColor] align:UITextAlignmentCenter];
    t.text = @"Настройки";
    [p addSubview:t];
    UILabel *a = [self label:CGRectMake(24, 64, 300, 24) size:18 bold:YES color:[UIColor blackColor] align:UITextAlignmentLeft];
    a.text = @"Задержка звука";
    [p addSubview:a];
    latLbl = [self label:CGRectMake(24, 92, 250, 22) size:16 bold:NO color:[UIColor colorWithWhite:0.35 alpha:1] align:UITextAlignmentLeft];
    [p addSubview:latLbl];
    latStep = [[UIStepper alloc] initWithFrame:CGRectMake(520 - 24 - 94, 74, 94, 27)];
    latStep.minimumValue = -300; latStep.maximumValue = 300; latStep.stepValue = 10;
    latStep.value = [AGStore intForKey:@"latency" def:0];
    [latStep addTarget:self action:@selector(latChanged) forControlEvents:UIControlEventValueChanged];
    [p addSubview:latStep];
    UILabel *h = [self label:CGRectMake(24, 124, 472, 60) size:13 bold:NO color:[UIColor colorWithWhite:0.4 alpha:1] align:UITextAlignmentLeft];
    h.numberOfLines = 3;
    h.text = @"Если ноты приходят на линию раньше музыки, сдвиньте вправо (плюс); если позже — влево (минус). Шаг 10 мс.";
    [p addSubview:h];
    [self latChanged];
    UILabel *shl = [self label:CGRectMake(24, 192, 300, 24) size:18 bold:YES color:[UIColor blackColor] align:UITextAlignmentLeft];
    shl.text = @"Тряска поля при попадании";
    [p addSubview:shl];
    UISwitch *shs = [[UISwitch alloc] initWithFrame:CGRectMake(520 - 24 - 94, 188, 94, 27)];
    shs.on = [AGStore intForKey:@"shake" def:1] != 0;
    [shs addTarget:self action:@selector(shakeChanged:) forControlEvents:UIControlEventValueChanged];
    [p addSubview:shs];
    UIButton *rs = [UIButton buttonWithType:UIButtonTypeCustom];
    rs.frame = CGRectMake(24, 240, 472, 50);
    [rs setBackgroundImage:AGGlossButton(CGSizeMake(472, 50), 9, [UIColor colorWithRed:0.95 green:0.55 blue:0.50 alpha:1], [UIColor colorWithRed:0.75 green:0.15 blue:0.12 alpha:1]) forState:UIControlStateNormal];
    [rs setTitle:@"Сбросить результаты" forState:UIControlStateNormal];
    rs.titleLabel.font = [UIFont boldSystemFontOfSize:18];
    [rs addTarget:self action:@selector(resetTapped) forControlEvents:UIControlEventTouchUpInside];
    [p addSubview:rs];
    UIButton *ok = [UIButton buttonWithType:UIButtonTypeCustom];
    ok.frame = CGRectMake(24, 308, 472, 56);
    [ok setBackgroundImage:AGGlossButton(CGSizeMake(472, 56), 9, [UIColor colorWithRed:0.45 green:0.68 blue:0.95 alpha:1], [UIColor colorWithRed:0.10 green:0.36 blue:0.78 alpha:1]) forState:UIControlStateNormal];
    [ok setTitle:@"Готово" forState:UIControlStateNormal];
    ok.titleLabel.font = [UIFont boldSystemFontOfSize:20];
    [ok addTarget:self action:@selector(closeSettings) forControlEvents:UIControlEventTouchUpInside];
    [p addSubview:ok];
    [self.view addSubview:settingsView];
}

- (void)latChanged {
    NSInteger v = (NSInteger)latStep.value;
    [AGStore setInt:v forKey:@"latency"];
    latLbl.text = [NSString stringWithFormat:@"%+d мс", (int)v];
}

- (void)shakeChanged:(UISwitch *)sw { [AGStore setInt:(sw.on ? 1 : 0) forKey:@"shake"]; }

- (void)closeSettings { [settingsView removeFromSuperview]; settingsView = nil; }

- (void)resetTapped {
    UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Сбросить результаты?" message:@"Лучшие результаты и звёзды по всем пьесам будут стёрты." delegate:self cancelButtonTitle:@"Отмена" otherButtonTitles:@"Сбросить", nil];
    [a show];
}

- (void)alertView:(UIAlertView *)a clickedButtonAtIndex:(NSInteger)i {
    if (i == 1) {
        [AGStore resetAll];
        [pieceTable reloadData];
        [pieceTable selectRowAtIndexPath:[NSIndexPath indexPathForRow:selT inSection:0] animated:NO scrollPosition:UITableViewScrollPositionNone];
    }
}
@end

#pragma mark - приложение

@implementation AppDelegate
@synthesize window;
- (BOOL)application:(UIApplication *)a didFinishLaunchingWithOptions:(NSDictionary *)o {
    AGCrashInstall();
    [[AVAudioSession sharedInstance] setCategory:AVAudioSessionCategoryPlayback error:nil];
    [[AVAudioSession sharedInstance] setActive:YES error:nil];
    self.window = [[UIWindow alloc] initWithFrame:[[UIScreen mainScreen] bounds]];
    self.window.backgroundColor = [UIColor blackColor];
    self.window.rootViewController = [[MenuVC alloc] init];
    [self.window makeKeyAndVisible];
    NSString *rep = AGCrashReport();
    if (rep) [[[UIAlertView alloc] initWithTitle:@"Прошлый запуск завершился аварийно" message:rep delegate:nil cancelButtonTitle:@"Закрыть" otherButtonTitles:nil] show];
    return YES;
}
- (void)applicationDidReceiveMemoryWarning:(UIApplication *)a { AGMemoryWarning(); }
@end

int main(int argc, char *argv[]) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, @"AppDelegate");
    }
}
