#import "GameVC.h"
#import "Crash.h"

#define KEYS 11
static const CGFloat kHY = 191.6;     // точка схода перспективы
static const CGFloat kYH = 295.0;     // горизонт: здесь ноты появляются
static const CGFloat kBar = 666.0;    // линия нажатия
static const CGFloat kCX = 512.0;
static const CGFloat kHalf = 490.0;   // полуширина поля на линии нажатия
static const float kPA = 2.4f;
static const CGFloat kLaneW = 980.0 / KEYS;
static const float kFalls[3] = {1.7f, 1.2f, 0.85f};     // скорость 1/2/3

static CGFloat SOfY(CGFloat y) {
    CGFloat s = (y - kHY) / (kBar - kHY);
    return s < 0 ? 0 : (s > 1 ? 1 : s);
}

// время до ноты (сек) -> экранная y; после линии — равномерно вниз
static CGFloat YOfDt(float dt, float fall) {
    float z = dt / fall;
    if (z <= 0) return kBar - dt * (kBar - kYH) / fall;
    float s = fmaxf(0, 1 - z) / (1 + kPA * z);
    return kYH + (kBar - kYH) * s;
}

static CGFloat XAt(int key, CGFloat s) { return kCX + (((CGFloat)key + 0.5) * kLaneW - kHalf) * s; }
static CGFloat XEdge(CGFloat u, CGFloat s) { return kCX + (u * kLaneW - kHalf) * s; }

static UIImage *GFX(NSString *name) {
    NSString *p = [[[NSBundle mainBundle] resourcePath] stringByAppendingPathComponent:[@"gfx" stringByAppendingPathComponent:name]];
    return [UIImage imageWithContentsOfFile:p];
}

#pragma mark - пул слоёв

@interface AGPool : NSObject {
    NSMutableArray *layers;
    CALayer *host;
    CGImageRef img;
    CGSize size;
    int used, lastUsed;
}
- (id)initWithHost:(CALayer *)h image:(UIImage *)im;
- (void)begin;
- (CALayer *)next;
- (void)end;
@end

@implementation AGPool
- (id)initWithHost:(CALayer *)h image:(UIImage *)im {
    if ((self = [super init])) {
        layers = [NSMutableArray array];
        host = h;
        img = CGImageRetain(im.CGImage);
        size = im.size;
    }
    return self;
}
- (void)dealloc { if (img) CGImageRelease(img); }
- (void)begin { used = 0; }
- (CALayer *)next {
    CALayer *l;
    if (used < (int)[layers count]) {
        l = [layers objectAtIndex:used];
    } else {
        l = [CALayer layer];
        l.anchorPoint = CGPointMake(0, 0);
        l.position = CGPointMake(0, 0);
        l.bounds = CGRectMake(0, 0, size.width, size.height);
        l.contents = (__bridge id)img;
        l.hidden = YES;
        [host addSublayer:l];
        [layers addObject:l];
    }
    used++;
    l.hidden = NO;
    return l;
}
- (void)end {
    for (int i = used; i < (int)[layers count]; i++) {
        CALayer *l = [layers objectAtIndex:i];
        if (!l.hidden) l.hidden = YES;
    }
}
@end

#pragma mark - вид поля (касания)

@interface AGGameView : UIView {
    NSMutableDictionary *touchKey;
}
@property (nonatomic, copy) void (^pressBlock)(int);
@property (nonatomic, copy) void (^releaseBlock)(int);
@end

@implementation AGGameView
@synthesize pressBlock, releaseBlock;
- (id)initWithFrame:(CGRect)f {
    if ((self = [super initWithFrame:f])) {
        self.multipleTouchEnabled = YES;
        self.exclusiveTouch = NO;
        touchKey = [NSMutableDictionary dictionary];
    }
    return self;
}
// колонка с учётом перспективы: чем выше палец, тем уже поле
- (int)keyAt:(CGPoint)p {
    CGFloat s = (p.y - kHY) / (kBar - kHY);
    if (s < 0.2) s = 0.2;
    if (s > 1) s = 1;
    CGFloat u = (p.x - kCX) / s + kHalf;
    int k = (int)floor(u / kLaneW);
    return k < 0 ? 0 : (k > KEYS - 1 ? KEYS - 1 : k);
}
- (NSValue *)idFor:(UITouch *)t { return [NSValue valueWithPointer:(__bridge const void *)t]; }
- (void)touchesBegan:(NSSet *)touches withEvent:(UIEvent *)e {
    for (UITouch *t in touches) {
        int k = [self keyAt:[t locationInView:self]];
        [touchKey setObject:[NSNumber numberWithInt:k] forKey:[self idFor:t]];
        if (pressBlock) pressBlock(k);
    }
}
- (void)touchesMoved:(NSSet *)touches withEvent:(UIEvent *)e {
    for (UITouch *t in touches) {
        NSNumber *old = [touchKey objectForKey:[self idFor:t]];
        if (!old) continue;
        int k = [self keyAt:[t locationInView:self]];
        if (k != [old intValue]) {
            if (releaseBlock) releaseBlock([old intValue]);
            [touchKey setObject:[NSNumber numberWithInt:k] forKey:[self idFor:t]];
            if (pressBlock) pressBlock(k);   // палец перешёл в соседнюю колонку — глиссандо проводится движением
        }
    }
}
- (void)endTouches:(NSSet *)touches {
    for (UITouch *t in touches) {
        NSValue *id_ = [self idFor:t];
        NSNumber *old = [touchKey objectForKey:id_];
        if (old) {
            if (releaseBlock) releaseBlock([old intValue]);
            [touchKey removeObjectForKey:id_];
        }
    }
}
- (void)touchesEnded:(NSSet *)touches withEvent:(UIEvent *)e { [self endTouches:touches]; }
- (void)touchesCancelled:(NSSet *)touches withEvent:(UIEvent *)e { [self endTouches:touches]; }
- (void)releaseAll {
    for (NSNumber *k in [touchKey allValues]) if (releaseBlock) releaseBlock([k intValue]);
    [touchKey removeAllObjects];
}
@end

#pragma mark - картинки

static UIImage *BodyImage(UIColor *c1, UIColor *c2) {
    return AGImage(CGSizeMake(32, 64), ^(CGContextRef c) {
        const CGFloat loc[2] = {0, 1};
        AGGrad(c, CGRectMake(0, 0, 32, 64), [NSArray arrayWithObjects:c1, c2, nil], loc);
    });
}

static UIImage *DotRingImage(void) {
    return AGImage(CGSizeMake(32, 32), ^(CGContextRef c) {
        CGContextSetStrokeColorWithColor(c, [UIColor colorWithRed:1 green:0.85 blue:0.6 alpha:1].CGColor);
        CGContextSetLineWidth(c, 3);
        CGContextStrokeEllipseInRect(c, CGRectMake(5, 5, 22, 22));
    });
}

static UIImage *PauseImage(void) {
    return AGImage(CGSizeMake(54, 54), ^(CGContextRef c) {
        CGContextSetFillColorWithColor(c, [UIColor colorWithWhite:0 alpha:0.3].CGColor);
        CGContextFillEllipseInRect(c, CGRectMake(2, 2, 50, 50));
        CGContextSetStrokeColorWithColor(c, [UIColor colorWithWhite:0.92 alpha:0.85].CGColor);
        CGContextSetLineWidth(c, 2);
        CGContextStrokeEllipseInRect(c, CGRectMake(2, 2, 50, 50));
        CGContextSetFillColorWithColor(c, [UIColor colorWithWhite:0.93 alpha:1].CGColor);
        CGContextFillRect(c, CGRectMake(19, 16, 5, 22));
        CGContextFillRect(c, CGRectMake(31, 16, 5, 22));
    });
}

#pragma mark - контроллер игры

typedef struct { float t; int key; int grade; } AGRing;

@interface GameVC () {
    NSDictionary *track;
    NSString *composerName;
    NSInteger diff, speed;
    float fall, latency;

    AGEngine *engine;
    AVAudioPlayer *player;
    CADisplayLink *link;
    double lastT, clock;
    BOOL running, paused, trackOn, finished;
    float endT;

    AGGameView *gv;
    CALayer *world;
    AGPool *tapW, *tapO, *bodies, *bands, *orange, *dots;
    CALayer *column[KEYS], *cloud[KEYS], *sparks[8];
    AGRing ringState[8];
    float hitAge[KEYS];
    BOOL shakeOn;
    float shakeT, shakeAmp;

    UILabel *scoreLbl, *bestLbl, *titleLbl, *subLbl, *popTitle, *popGhost, *comboLbl, *comboGhost, *readyLbl;
    UILabel *cntName[4], *cntVal[4];
    UIImageView *starView[5];
    UIView *popBox;
    UIButton *pauseBtn;
    UIView *pauseView, *resultView;
    int lastScoreShown, lastCnt;
    float popAge; int popGrade;
}
@end

@implementation GameVC
@synthesize onClose;

- (id)initWithTrack:(NSDictionary *)t composer:(NSString *)c diff:(NSInteger)d speed:(NSInteger)s {
    if ((self = [super init])) {
        track = t; composerName = c; diff = d; speed = s;
        fall = kFalls[s < 0 ? 0 : (s > 2 ? 2 : s)];
        latency = (float)[AGStore intForKey:@"latency" def:0] / 1000.0f;
        shakeOn = [AGStore intForKey:@"shake" def:1] != 0;
        for (int k = 0; k < KEYS; k++) hitAge[k] = 9;
    }
    return self;
}

- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return UIInterfaceOrientationIsLandscape(o); }
- (BOOL)prefersStatusBarHidden { return YES; }

- (UILabel *)label:(CGRect)f size:(CGFloat)sz bold:(BOOL)b color:(UIColor *)c align:(UITextAlignment)a {
    UILabel *l = [[UILabel alloc] initWithFrame:f];
    l.backgroundColor = [UIColor clearColor];
    l.font = b ? [UIFont boldSystemFontOfSize:sz] : [UIFont systemFontOfSize:sz];
    l.textColor = c;
    l.textAlignment = a;
    return l;
}
- (UILabel *)italic:(CGRect)f size:(CGFloat)sz color:(UIColor *)c align:(UITextAlignment)a {
    UILabel *l = [self label:f size:sz bold:NO color:c align:a];
    l.font = [UIFont italicSystemFontOfSize:sz];
    return l;
}

- (void)loadView {
    gv = [[AGGameView alloc] initWithFrame:CGRectMake(0, 0, AG_W, AG_H)];
    gv.backgroundColor = [UIColor blackColor];
    gv.opaque = YES;
    self.view = gv;
    __unsafe_unretained GameVC *me = self;
    gv.pressBlock = ^(int k) { [me pressKey:k]; };
    gv.releaseBlock = ^(int k) { [me releaseKey:k]; };

    UIImage *fieldImg = GFX(@"field.jpg");
    CGImageRef fcg = fieldImg.CGImage;
    // неподвижная копия под «трясущимся» миром, чтобы при отдаче не мелькал край
    CALayer *under = [CALayer layer];
    under.frame = CGRectMake(0, 0, AG_W, AG_H);
    under.contents = (__bridge id)fcg;
    [gv.layer addSublayer:under];
    world = [CALayer layer];
    world.frame = CGRectMake(0, 0, AG_W, AG_H);
    world.contents = (__bridge id)fcg;
    [gv.layer addSublayer:world];
    CALayer *root = world;

    // колонки света (в перспективе) и облака на линии нажатия
    UIImage *ci = GFX(@"column.png"), *cl = GFX(@"cloud.png");
    CGFloat yTop = kYH + 20, sTop = (yTop - kHY) / (kBar - kHY);
    CGFloat yBot = kBar + 30, sBot = (yBot - kHY) / (kBar - kHY);
    for (int k = 0; k < KEYS; k++) {
        CALayer *l = [CALayer layer];
        l.anchorPoint = CGPointMake(0, 0); l.position = CGPointMake(0, 0);
        l.bounds = CGRectMake(0, 0, ci.size.width, ci.size.height);
        l.contents = (__bridge id)ci.CGImage;
        AGPlaceQuad(l, CGPointMake(XEdge(k - 0.12, sTop), yTop), CGPointMake(XEdge(k + 1.12, sTop), yTop),
                    CGPointMake(XEdge(k + 1.12, sBot), yBot), CGPointMake(XEdge(k - 0.12, sBot), yBot));
        l.opacity = 0;
        [root addSublayer:l];
        column[k] = l;
    }
    tapW = [[AGPool alloc] initWithHost:root image:GFX(@"note_white.png")];
    orange = [[AGPool alloc] initWithHost:root image:GFX(@"note_orange.png")];
    bodies = [[AGPool alloc] initWithHost:root image:BodyImage([UIColor colorWithRed:1 green:0.72 blue:0.25 alpha:0.9], [UIColor colorWithRed:1 green:0.72 blue:0.25 alpha:0.15])];
    bands = [[AGPool alloc] initWithHost:root image:BodyImage([UIColor colorWithWhite:1 alpha:0.92], [UIColor colorWithWhite:1 alpha:0.92])];
    dots = [[AGPool alloc] initWithHost:root image:DotRingImage()];
    CGFloat cw = kLaneW * 5.0, ch = cw * 0.5;
    for (int k = 0; k < KEYS; k++) {
        CALayer *l = [CALayer layer];
        l.bounds = CGRectMake(0, 0, cw, ch);
        l.position = CGPointMake(XAt(k, 1), kBar - 4);
        l.contents = (__bridge id)cl.CGImage;
        l.opacity = 0;
        [root addSublayer:l];
        cloud[k] = l;
    }
    UIImage *si = GFX(@"sparks.png");
    for (int i = 0; i < 8; i++) {
        CALayer *l = [CALayer layer];
        l.bounds = CGRectMake(0, 0, 300, 170);
        l.contents = (__bridge id)si.CGImage;
        l.contentsRect = CGRectMake(0.1 * (i % 5), 0.1 * (i % 4), 0.293, 0.295);
        l.opacity = 0;
        [root addSublayer:l];
        sparks[i] = l;
        ringState[i].t = 9;
    }

    // HUD: счётчики оценок
    NSArray *names = [NSArray arrayWithObjects:@"Идеально", @"Отлично", @"Хорошо", @"Промах", nil];
    CGFloat xs[4] = {262, 410, 566, 716};
    for (int i = 0; i < 4; i++) {
        cntName[i] = [self italic:CGRectMake(xs[i] - 110, 86, 110, 18) size:13 color:[UIColor colorWithWhite:0.82 alpha:0.6] align:UITextAlignmentRight];
        cntName[i].text = [names objectAtIndex:i];
        [gv addSubview:cntName[i]];
        cntVal[i] = [self italic:CGRectMake(xs[i] + 10, 82, 90, 32) size:27 color:(i == 3 ? [UIColor colorWithRed:1 green:0.6 blue:0.54 alpha:1] : [UIColor colorWithRed:0.91 green:0.85 blue:0.63 alpha:1]) align:UITextAlignmentLeft];
        cntVal[i].text = @"0";
        [gv addSubview:cntVal[i]];
    }
    // звёзды на месте полоски прогресса
    for (int i = 0; i < 5; i++) {
        starView[i] = [[UIImageView alloc] initWithImage:AGStar(36, NO)];
        starView[i].frame = CGRectMake(512 + (i - 2) * 50 - 18, 148, 36, 36);
        [gv addSubview:starView[i]];
    }
    // счёт и лучшее комбо — справа посередине
    UILabel *sl = [self label:CGRectMake(800, 352, 200, 18) size:14 bold:NO color:[UIColor colorWithWhite:0.8 alpha:0.5] align:UITextAlignmentRight];
    sl.text = @"Счёт"; [gv addSubview:sl];
    scoreLbl = [self italic:CGRectMake(660, 368, 340, 36) size:30 color:[UIColor whiteColor] align:UITextAlignmentRight];
    scoreLbl.text = @"0"; [gv addSubview:scoreLbl];
    UILabel *bl = [self label:CGRectMake(800, 418, 200, 18) size:14 bold:NO color:[UIColor colorWithWhite:0.8 alpha:0.5] align:UITextAlignmentRight];
    bl.text = @"Лучшее комбо"; [gv addSubview:bl];
    bestLbl = [self italic:CGRectMake(760, 432, 240, 40) size:32 color:[UIColor colorWithRed:1 green:0.83 blue:0.35 alpha:1] align:UITextAlignmentRight];
    bestLbl.font = [UIFont fontWithName:@"Helvetica-BoldOblique" size:32] ?: [UIFont boldSystemFontOfSize:32];
    bestLbl.text = @"0"; [gv addSubview:bestLbl];

    // нижняя панель: название слева, режим справа
    titleLbl = [self label:CGRectMake(26, 728, 480, 22) size:15 bold:NO color:[UIColor colorWithWhite:0.86 alpha:0.55] align:UITextAlignmentLeft];
    NSArray *dn = [NSArray arrayWithObjects:@"Лайт", @"Нормал", @"Техника", nil];
    NSString *cs = composerName;
    NSArray *parts = [cs componentsSeparatedByString:@" "];
    if ([parts count] > 1) cs = [parts lastObject];
    titleLbl.text = [[NSString stringWithFormat:@"%@ · %@", cs, [track objectForKey:@"title"]] uppercaseString];
    [gv addSubview:titleLbl];
    subLbl = [self label:CGRectMake(538, 728, 460, 22) size:15 bold:NO color:[UIColor colorWithWhite:0.86 alpha:0.6] align:UITextAlignmentRight];
    subLbl.text = [[NSString stringWithFormat:@"скорость %d · %@", (int)speed + 1, [dn objectAtIndex:diff]] uppercaseString];
    [gv addSubview:subLbl];

    pauseBtn = [UIButton buttonWithType:UIButtonTypeCustom];
    pauseBtn.frame = CGRectMake(941, 213, 54, 54);
    [pauseBtn setImage:PauseImage() forState:UIControlStateNormal];
    [pauseBtn addTarget:self action:@selector(pauseTapped) forControlEvents:UIControlEventTouchUpInside];
    [gv addSubview:pauseBtn];

    // оценка и комбо по центру: вспыхивают, потом «усаживаются»
    popBox = [[UIView alloc] initWithFrame:CGRectMake(262, 350, 500, 140)];
    popBox.alpha = 0;
    popBox.userInteractionEnabled = NO;
    [gv addSubview:popBox];
    UIColor *gold = [UIColor colorWithRed:0.96 green:0.88 blue:0.62 alpha:1];
    popGhost = [self label:CGRectMake(14, 4, 500, 50) size:40 bold:NO color:[gold colorWithAlphaComponent:0.35] align:UITextAlignmentCenter];
    [popBox addSubview:popGhost];
    popTitle = [self label:CGRectMake(0, 4, 500, 50) size:40 bold:NO color:gold align:UITextAlignmentCenter];
    popTitle.shadowColor = [UIColor colorWithRed:1 green:0.8 blue:0.3 alpha:0.6]; popTitle.shadowOffset = CGSizeMake(0, 0);
    [popBox addSubview:popTitle];
    comboGhost = [self italic:CGRectMake(8, 56, 500, 70) size:56 color:[UIColor colorWithWhite:1 alpha:0.3] align:UITextAlignmentCenter];
    [popBox addSubview:comboGhost];
    comboLbl = [self italic:CGRectMake(0, 56, 500, 70) size:56 color:[UIColor colorWithWhite:0.97 alpha:1] align:UITextAlignmentCenter];
    [popBox addSubview:comboLbl];

    readyLbl = [self label:CGRectMake(312, 330, 400, 50) size:30 bold:YES color:[UIColor whiteColor] align:UITextAlignmentCenter];
    readyLbl.text = @"Приготовьтесь";
    readyLbl.shadowColor = [UIColor blackColor]; readyLbl.shadowOffset = CGSizeMake(0, 1);
    readyLbl.userInteractionEnabled = NO;
    [gv addSubview:readyLbl];
    lastCnt = -1;
}

- (void)viewDidAppear:(BOOL)animated {
    [super viewDidAppear:animated];
    if (!engine) [self startPlay];
}

- (void)startPlay {
    static const char *sfx[3] = {"l", "n", "t"};
    NSInteger tid = [[track objectForKey:@"id"] integerValue];
    NSData *d = [NSData dataWithContentsOfFile:[AGCatalog dataPath:[NSString stringWithFormat:@"charts/%d_%s.json", (int)tid, sfx[diff]]]];
    NSDictionary *j = d ? [NSJSONSerialization JSONObjectWithData:d options:0 error:nil] : nil;
    NSArray *raw = [j isKindOfClass:[NSDictionary class]] ? [j objectForKey:@"n"] : nil;
    if (![raw count]) {
        UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Нет карты" message:@"Для этой пьесы нет готового ритмического рисунка." delegate:self cancelButtonTitle:@"Назад" otherButtonTitles:nil];
        a.tag = 1;
        [a show];
        return;
    }
    engine = [[AGEngine alloc] initWithChart:raw];
    __unsafe_unretained GameVC *me = self;
    engine.onJudge = ^(int grade, int key, int combo) { [me judged:grade key:key combo:combo]; };

    NSError *err = nil;
    NSString *ap = [AGCatalog dataPath:[NSString stringWithFormat:@"audio/%d.m4a", (int)tid]];
    player = [[AVAudioPlayer alloc] initWithContentsOfURL:[NSURL fileURLWithPath:ap] error:&err];
    [player prepareToPlay];
    endT = engine->endT;
    if (player && player.duration > endT) endT = (float)player.duration;
    endT += 1.5f;

    AGRunBegin((int)tid, (int)diff, (int)speed + 1);
    clock = -0.8;
    lastT = CACurrentMediaTime();
    running = YES; paused = NO; trackOn = NO; finished = NO;
    link = [CADisplayLink displayLinkWithTarget:self selector:@selector(tick:)];
    [link addToRunLoop:[NSRunLoop mainRunLoop] forMode:NSRunLoopCommonModes];
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(appInactive) name:UIApplicationWillResignActiveNotification object:nil];
}

- (void)appInactive { AGRunEnd(); if (running && !paused && !finished) [self pauseTapped]; }

- (void)alertView:(UIAlertView *)a clickedButtonAtIndex:(NSInteger)i { [self closeGame]; }

#pragma mark ввод

- (void)pressKey:(int)k {
    if (!running || paused || finished) return;
    [engine press:k at:(float)(clock - latency)];
}
- (void)releaseKey:(int)k {
    if (engine) [engine liftKey:k];
}

- (void)judged:(int)grade key:(int)key combo:(int)combo {
    popGrade = grade;
    popAge = 0;
    NSString *t = grade == 0 ? @"Идеально" : (grade == 1 ? @"Отлично" : (grade == 2 ? @"Хорошо" : @"Промах"));
    t = [t uppercaseString];
    NSMutableString *sp = [NSMutableString string];
    for (NSUInteger i = 0; i < [t length]; i++) {
        if (i) [sp appendString:@" "];
        [sp appendString:[t substringWithRange:NSMakeRange(i, 1)]];
    }
    popTitle.text = sp; popGhost.text = sp;
    UIColor *tc = grade == 3 ? [UIColor colorWithRed:1 green:0.6 blue:0.55 alpha:1] : [UIColor colorWithRed:0.96 green:0.88 blue:0.62 alpha:1];
    popTitle.textColor = tc; popGhost.textColor = [tc colorWithAlphaComponent:0.35];
    NSString *cs = (grade == 3 || combo < 1) ? @"" : [NSString stringWithFormat:@"%d", combo];
    comboLbl.text = cs; comboGhost.text = cs;
    popBox.alpha = 1;
    if (grade < 3) {
        hitAge[key] = 0;
        int slot = 0;
        for (int i = 0; i < 8; i++) if (ringState[i].t > ringState[slot].t) slot = i;
        ringState[slot].t = 0; ringState[slot].key = key; ringState[slot].grade = grade;
        if (shakeOn) { shakeT = 0; shakeAmp = grade == 0 ? 5.0f : (grade == 1 ? 3.5f : 2.0f); }
    }
}

#pragma mark кадр

- (void)tick:(CADisplayLink *)dl {
    if (!running || paused || finished) return;
    double now = CACurrentMediaTime();
    double dt = now - lastT;
    lastT = now;
    if (dt > 0.1) dt = 0.1;
    clock += dt;
    if (player) {
        if (!trackOn) {
            if (clock >= 0) { [player play]; trackOn = YES; }
        } else if (player.playing) {
            double pos = player.currentTime, drift = pos - clock;
            if (fabs(drift) > 0.15) clock = pos;
            else if (fabs(drift) > 0.004) clock += drift * 0.12;
        }
    }
    float ct = (float)(clock - latency);
    [engine judgeTime:ct];
    [self renderAt:ct dt:(float)dt];
    AGRunTick(clock, engine->first, engine->count);
    if (clock > endT) [self finishGame];
}

static void PlaceTile(CALayer *l, int key, CGFloat y, CGFloat halfLane, CGFloat th) {
    CGFloat s = SOfY(y);
    CGFloat h = fmax(3.0, th * s);
    CGFloat yT = y - h / 2, yB = y + h / 2;
    CGFloat sT = SOfY(yT), sB = SOfY(yB);
    CGFloat xT = XAt(key, sT), xB = XAt(key, sB);
    AGPlaceQuad(l, CGPointMake(xT - halfLane * sT, yT), CGPointMake(xT + halfLane * sT, yT),
                CGPointMake(xB + halfLane * sB, yB), CGPointMake(xB - halfLane * sB, yB));
}

static void PlaceBand(CALayer *l, int k0, CGFloat y0, int k1, CGFloat y1, CGFloat halfLane) {
    // y0 — ближний (нижний) конец, y1 — дальний (верхний)
    CGFloat s0 = SOfY(y0), s1 = SOfY(y1);
    CGFloat x0 = XAt(k0, s0), x1 = XAt(k1, s1);
    AGPlaceQuad(l, CGPointMake(x1 - halfLane * s1, y1), CGPointMake(x1 + halfLane * s1, y1),
                CGPointMake(x0 + halfLane * s0, y0), CGPointMake(x0 - halfLane * s0, y0));
}

static const CGFloat kWhiteHalf = kLaneW * 0.39, kWhiteH = 26.0;
static const CGFloat kOrangeHalf = kLaneW * 0.585, kOrangeH = 86.0;

- (void)refreshHUD {
    AGStats s = engine ? engine->st : (AGStats){0};
    int key = s.p * 7 + s.gt * 13 + s.g * 17 + s.m * 19 + s.maxCombo * 23;
    if (key == lastCnt && engine) return;
    lastCnt = key;
    int v[4] = {s.p, s.gt, s.g, s.m};
    for (int i = 0; i < 4; i++) cntVal[i].text = [NSString stringWithFormat:@"%d", v[i]];
    bestLbl.text = [NSString stringWithFormat:@"%d", s.maxCombo];
    int done = s.p + s.gt + s.g + s.m;
    int stars = 0;
    if (done > 0) {
        float acc = (s.p + s.gt * 0.8f + s.g * 0.6f) / done;
        stars = acc >= 0.95f ? 5 : (acc >= 0.85f ? 4 : (acc >= 0.70f ? 3 : (acc >= 0.50f ? 2 : 1)));
    }
    static UIImage *sOn, *sOff;
    if (!sOn) { sOn = AGStar(36, YES); sOff = AGStar(36, NO); }
    for (int i = 0; i < 5; i++) starView[i].image = i < stars ? sOn : sOff;
}

- (void)renderAt:(float)ct dt:(float)dt {
    [CATransaction begin];
    [CATransaction setDisableActions:YES];
    [tapW begin]; [orange begin]; [bodies begin]; [bands begin]; [dots begin];
    AGNote *N = engine->notes;
    int cnt = engine->count;
    for (int i = engine->first; i < cnt; i++) {
        AGNote *n = &N[i];
        float d = n->t - ct;
        if (d > fall) break;
        if (n->state == 2) continue;
        BOOL holding = (n->state == 1);
        // удержание: тело от головы до хвоста
        if (n->kind == 1 && n->end > n->t) {
            float tailDt = fminf(n->end - ct, fall * 0.999f);
            CGFloat yH = holding ? kBar : YOfDt(d, fall);
            CGFloat yTl = YOfDt(tailDt, fall);
            if (yH > yTl + 1) {
                CALayer *b = [bodies next];
                CGFloat sH = SOfY(yH), sT = SOfY(yTl);
                CGFloat xH = XAt(n->key, sH), xT = XAt(n->key, sT);
                CGFloat hw = kLaneW * 0.17;
                AGPlaceQuad(b, CGPointMake(xT - hw * sT, yTl), CGPointMake(xT + hw * sT, yTl),
                            CGPointMake(xH + hw * sH, yH), CGPointMake(xH - hw * sH, yH));
                b.opacity = holding ? 1.0f : 0.8f;
            }
        }
        if (n->kind == 2) {
            // глиссандо: тонкая белая линия от предыдущей ноты цепочки, колечко на конце, оранжевая плита
            if (i > 0) {
                AGNote *p = &N[i - 1];
                if (n->t - p->t < 0.3f) {
                    CGFloat yA = YOfDt(fmaxf(p->t - ct, 0), fall);
                    CGFloat yB = YOfDt(fminf(d, fall * 0.999f), fall);
                    if (yA > yB + 1) { CALayer *b = [bands next]; PlaceBand(b, p->key, yA, n->key, yB, kLaneW * 0.02); b.opacity = 0.95f; }
                }
            }
            CGFloat y = YOfDt(d, fall);
            if (y > kYH + 2) { CALayer *dm = [orange next]; PlaceTile(dm, n->key, y, kOrangeHalf, kOrangeH); }
            continue;
        }
        CGFloat y = holding ? kBar : YOfDt(d, fall);
        if (y < kYH + 2) continue;
        BOOL chainHead = (i + 1 < cnt && N[i + 1].kind == 2 && N[i + 1].t - n->t < 0.3f);
        if (chainHead || n->kind == 1) {
            CALayer *tl = [orange next];
            PlaceTile(tl, n->key, y, kOrangeHalf, kOrangeH);
        } else {
            CALayer *tl = [tapW next];
            PlaceTile(tl, n->key, y, kWhiteHalf, kWhiteH);
        }
    }
    [tapW end]; [orange end]; [bodies end]; [bands end]; [dots end];

    // свет: колонка полосы и облако на линии — по времени с последнего попадания
    for (int k = 0; k < KEYS; k++) {
        if (hitAge[k] < 9) hitAge[k] += dt;
        float a = hitAge[k], colA = 0, cloudA = 0;
        if (a < 0.55f) colA = (a < 0.04f ? a / 0.04f : expf(-(a - 0.04f) * 5.5f)) * 0.8f;
        if (a < 0.4f) cloudA = a < 0.03f ? 0.7f + a / 0.03f * 0.3f : expf(-(a - 0.03f) * 7.0f);
        if (engine->held[k] > 0) { colA = fmaxf(colA, 0.45f); cloudA = fmaxf(cloudA, 0.5f); }
        column[k].opacity = colA > 1 ? 1 : colA;
        cloud[k].opacity = cloudA > 1 ? 1 : cloudA;
    }
    // искры: плывут вверх и гаснут
    for (int i = 0; i < 8; i++) {
        if (ringState[i].t >= 0.7f) { if (sparks[i].opacity != 0) sparks[i].opacity = 0; continue; }
        ringState[i].t += dt;
        float u = ringState[i].t;
        sparks[i].position = CGPointMake(XAt(ringState[i].key, 1), kBar - 60 - u * 70);
        float o = (1 - u / 0.7f) * 0.95f;
        sparks[i].opacity = o < 0 ? 0 : o;
    }
    // отдача поля
    float off = 0;
    if (shakeOn && shakeT < 0.5f) {
        shakeT += dt;
        float t = shakeT;
        off = shakeAmp * sinf(fminf(t / 0.04f, 1) * (float)M_PI_2) * expf(-fmaxf(t - 0.04f, 0) * 12) * (t < 0.04f ? 1 : cosf((t - 0.04f) * 36));
    }
    world.position = CGPointMake(AG_W / 2, AG_H / 2 + off);
    [CATransaction commit];

    // HUD
    if (engine->st.score != lastScoreShown) {
        lastScoreShown = engine->st.score;
        scoreLbl.text = [NSString stringWithFormat:@"%d", lastScoreShown];
    }
    [self refreshHUD];
    popAge += dt;
    if (popBox.alpha > 0) {
        float big = expf(-popAge * 7);
        float sc = 0.78f + 0.22f * big + (popAge < 0.05f ? 0.1f * (1 - popAge / 0.05f) : 0);
        popBox.transform = CGAffineTransformMakeScale(sc, sc);
        popBox.alpha = 0.5f + 0.5f * big;
        CGRect g1 = popGhost.frame; g1.origin.x = 8 * big + 6; popGhost.frame = g1;
        CGRect g2 = comboGhost.frame; g2.origin.x = 7 * big; comboGhost.frame = g2;
    }
    if (clock >= 0.2 && readyLbl.alpha > 0) readyLbl.alpha = 0;
}

#pragma mark пауза, итоги

- (UIButton *)bigButton:(NSString *)title frame:(CGRect)f blue:(BOOL)blue action:(SEL)sel {
    UIButton *b = [UIButton buttonWithType:UIButtonTypeCustom];
    b.frame = f;
    UIColor *t = blue ? [UIColor colorWithRed:0.45 green:0.68 blue:0.95 alpha:1] : [UIColor colorWithWhite:0.80 alpha:1];
    UIColor *bo = blue ? [UIColor colorWithRed:0.10 green:0.36 blue:0.78 alpha:1] : [UIColor colorWithWhite:0.45 alpha:1];
    [b setBackgroundImage:[AGGlossButton(CGSizeMake(f.size.width, f.size.height), 9, t, bo) stretchableImageWithLeftCapWidth:20 topCapHeight:10] forState:UIControlStateNormal];
    [b setTitle:title forState:UIControlStateNormal];
    [b setTitleColor:(blue ? [UIColor whiteColor] : [UIColor colorWithWhite:0.1 alpha:1]) forState:UIControlStateNormal];
    b.titleLabel.font = [UIFont boldSystemFontOfSize:20];
    [b addTarget:self action:sel forControlEvents:UIControlEventTouchUpInside];
    return b;
}

- (UIView *)plateWithHeight:(CGFloat)h title:(NSString *)title {
    UIView *dim = [[UIView alloc] initWithFrame:CGRectMake(0, 0, AG_W, AG_H)];
    dim.backgroundColor = [UIColor colorWithWhite:0 alpha:0.62];
    UIView *p = [[UIView alloc] initWithFrame:CGRectMake((AG_W - 440) / 2, (AG_H - h) / 2, 440, h)];
    p.backgroundColor = [UIColor colorWithRed:0.16 green:0.20 blue:0.28 alpha:0.97];
    p.layer.cornerRadius = 14;
    p.layer.borderColor = [UIColor colorWithWhite:1 alpha:0.85].CGColor;
    p.layer.borderWidth = 2;
    p.tag = 77;
    [dim addSubview:p];
    UILabel *l = [self label:CGRectMake(0, 16, 440, 34) size:28 bold:YES color:[UIColor whiteColor] align:UITextAlignmentCenter];
    l.text = title;
    [p addSubview:l];
    return dim;
}

- (void)pauseTapped {
    if (finished || paused) return;
    paused = YES;
    [player pause];
    [gv releaseAll];
    for (int k = 0; k < KEYS; k++) engine->held[k] = 0;
    pauseView = [self plateWithHeight:300 title:@"Пауза"];
    UIView *p = [pauseView viewWithTag:77];
    [p addSubview:[self bigButton:@"Продолжить" frame:CGRectMake(40, 76, 360, 54) blue:YES action:@selector(resumeTapped)]];
    [p addSubview:[self bigButton:@"Заново" frame:CGRectMake(40, 146, 360, 54) blue:NO action:@selector(restartTapped)]];
    [p addSubview:[self bigButton:@"В меню" frame:CGRectMake(40, 216, 360, 54) blue:NO action:@selector(quitTapped)]];
    [gv addSubview:pauseView];
}

- (void)didReceiveMemoryWarning { AGMemoryWarning(); [super didReceiveMemoryWarning]; }

- (void)resumeTapped {
    [pauseView removeFromSuperview]; pauseView = nil;
    paused = NO;
    lastT = CACurrentMediaTime();
    if (trackOn) [player play];
}

- (void)teardownPlay {
    running = NO; AGRunEnd();
    [link invalidate]; link = nil;
    [player stop];
    [[NSNotificationCenter defaultCenter] removeObserver:self];
    engine.onJudge = nil;
}

- (void)restartTapped {
    [pauseView removeFromSuperview]; pauseView = nil;
    [resultView removeFromSuperview]; resultView = nil;
    [self teardownPlay];
    engine = nil; player = nil;
    for (int k = 0; k < KEYS; k++) { hitAge[k] = 9; }
    lastScoreShown = -1;
    scoreLbl.text = @"0";
    readyLbl.alpha = 1;
    popBox.alpha = 0; lastCnt = -1;
    [self refreshHUD];
    [self startPlay];
}

- (void)quitTapped { [self teardownPlay]; [self closeGame]; }

- (void)closeGame {
    [self dismissViewControllerAnimated:YES completion:self.onClose];
}

- (void)finishGame {
    if (finished) return;
    finished = YES;
    running = NO; AGRunEnd();
    [player stop];
    AGStats s = engine->st;
    float total = s.total > 0 ? s.total : 1;
    float acc = (s.p + s.gt * 0.8f + s.g * 0.6f) / total;
    int stars = acc >= 0.95f ? 5 : (acc >= 0.85f ? 4 : (acc >= 0.70f ? 3 : (acc >= 0.50f ? 2 : 1)));
    NSInteger tid = [[track objectForKey:@"id"] integerValue];
    BOOL isNew = s.score > [AGStore bestScoreFor:tid diff:diff];
    [AGStore saveScore:s.score acc:(NSInteger)(acc * 100 + 0.5f) stars:stars track:tid diff:diff];

    resultView = [self plateWithHeight:520 title:@"Итоги"];
    UIView *p = [resultView viewWithTag:77];
    UILabel *t = [self label:CGRectMake(20, 52, 400, 24) size:17 bold:NO color:[UIColor colorWithWhite:0.85 alpha:1] align:UITextAlignmentCenter];
    t.text = [track objectForKey:@"title"];
    [p addSubview:t];
    for (int i = 0; i < 5; i++) {
        UIImageView *iv = [[UIImageView alloc] initWithImage:AGStar(54, i < stars)];
        iv.frame = CGRectMake(30 + i * 76, 86, 54, 54);
        [p addSubview:iv];
    }
    UILabel *sc = [self label:CGRectMake(20, 148, 400, 50) size:44 bold:YES color:[UIColor whiteColor] align:UITextAlignmentCenter];
    sc.text = [NSString stringWithFormat:@"%d", s.score];
    [p addSubview:sc];
    UILabel *nb = [self label:CGRectMake(20, 198, 400, 22) size:16 bold:YES color:[UIColor colorWithRed:1 green:0.75 blue:0.3 alpha:1] align:UITextAlignmentCenter];
    nb.text = isNew ? @"Новый рекорд" : [NSString stringWithFormat:@"Точность %d%%", (int)(acc * 100 + 0.5f)];
    [p addSubview:nb];
    NSString *rows[5] = {@"Идеально", @"Отлично", @"Хорошо", @"Промах", @"Лучшее комбо"};
    int vals[5] = {s.p, s.gt, s.g, s.m, s.maxCombo};
    for (int i = 0; i < 5; i++) {
        UILabel *a = [self label:CGRectMake(70, 236 + i * 28, 200, 24) size:18 bold:NO color:[UIColor colorWithWhite:0.9 alpha:1] align:UITextAlignmentLeft];
        a.text = rows[i];
        [p addSubview:a];
        UILabel *b = [self label:CGRectMake(270, 236 + i * 28, 100, 24) size:18 bold:YES color:[UIColor whiteColor] align:UITextAlignmentRight];
        b.text = [NSString stringWithFormat:@"%d", vals[i]];
        [p addSubview:b];
    }
    [p addSubview:[self bigButton:@"Ещё раз" frame:CGRectMake(40, 396, 170, 54) blue:YES action:@selector(restartTapped)]];
    [p addSubview:[self bigButton:@"В меню" frame:CGRectMake(230, 396, 170, 54) blue:NO action:@selector(quitTapped)]];
    [gv addSubview:resultView];
}

- (void)dealloc {
    [link invalidate];
    [[NSNotificationCenter defaultCenter] removeObserver:self];
}
@end
