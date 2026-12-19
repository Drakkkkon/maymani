#import "AG.h"

#pragma mark - рисование

UIImage *AGImage(CGSize size, void (^draw)(CGContextRef c)) {
    UIGraphicsBeginImageContextWithOptions(size, NO, 1.0);
    CGContextRef c = UIGraphicsGetCurrentContext();
    draw(c);
    UIImage *im = UIGraphicsGetImageFromCurrentImageContext();
    UIGraphicsEndImageContext();
    return im;
}

void AGGrad(CGContextRef c, CGRect r, NSArray *colors, const CGFloat *locs) {
    NSUInteger n = [colors count];
    CGFloat comp[n * 4];
    for (NSUInteger i = 0; i < n; i++) {
        CGColorRef cc = [(UIColor *)[colors objectAtIndex:i] CGColor];
        const CGFloat *k = CGColorGetComponents(cc);
        size_t nc = CGColorGetNumberOfComponents(cc);
        if (nc >= 4) { comp[i * 4] = k[0]; comp[i * 4 + 1] = k[1]; comp[i * 4 + 2] = k[2]; comp[i * 4 + 3] = k[3]; }
        else { comp[i * 4] = k[0]; comp[i * 4 + 1] = k[0]; comp[i * 4 + 2] = k[0]; comp[i * 4 + 3] = nc > 1 ? k[1] : 1; }
    }
    CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB();
    CGGradientRef g = CGGradientCreateWithColorComponents(cs, comp, locs, n);
    CGContextSaveGState(c);
    CGContextClipToRect(c, r);
    CGContextDrawLinearGradient(c, g, CGPointMake(0, r.origin.y), CGPointMake(0, r.origin.y + r.size.height), 0);
    CGContextRestoreGState(c);
    CGGradientRelease(g);
    CGColorSpaceRelease(cs);
}

static UIColor *RGB(int r, int g, int b) { return [UIColor colorWithRed:r / 255.0 green:g / 255.0 blue:b / 255.0 alpha:1]; }

static CGPathRef RoundedPath(CGRect r, CGFloat rad) {
    return [UIBezierPath bezierPathWithRoundedRect:r cornerRadius:rad].CGPath;
}

UIImage *AGGlossButton(CGSize size, CGFloat radius, UIColor *top, UIColor *bot) {
    return AGImage(size, ^(CGContextRef c) {
        CGRect r = CGRectMake(0.5, 0.5, size.width - 1, size.height - 1);
        CGContextSaveGState(c);
        CGContextAddPath(c, RoundedPath(r, radius));
        CGContextClip(c);
        const CGFloat loc[2] = {0, 1};
        AGGrad(c, r, [NSArray arrayWithObjects:top, bot, nil], loc);
        // глянец: верхняя половина светлее
        CGRect hl = CGRectMake(0, 0, size.width, size.height * 0.5);
        const CGFloat loc2[2] = {0, 1};
        AGGrad(c, hl, [NSArray arrayWithObjects:[UIColor colorWithWhite:1 alpha:0.42], [UIColor colorWithWhite:1 alpha:0.08], nil], loc2);
        CGContextRestoreGState(c);
        CGContextSetStrokeColorWithColor(c, [UIColor colorWithWhite:0 alpha:0.55].CGColor);
        CGContextSetLineWidth(c, 1);
        CGContextAddPath(c, RoundedPath(r, radius));
        CGContextStrokePath(c);
    });
}

UIImage *AGStar(CGFloat s, BOOL filled) {
    return AGImage(CGSizeMake(s, s), ^(CGContextRef c) {
        CGFloat cx = s / 2, cy = s / 2 + s * 0.04, R = s * 0.48, r = R * 0.42;
        CGContextBeginPath(c);
        for (int i = 0; i < 10; i++) {
            CGFloat a = -M_PI / 2 + i * M_PI / 5;
            CGFloat rad = (i % 2 == 0) ? R : r;
            CGPoint p = CGPointMake(cx + cos(a) * rad, cy + sin(a) * rad);
            if (i == 0) CGContextMoveToPoint(c, p.x, p.y); else CGContextAddLineToPoint(c, p.x, p.y);
        }
        CGContextClosePath(c);
        if (filled) {
            CGContextSetFillColorWithColor(c, RGB(246, 160, 30).CGColor);
            CGContextSetStrokeColorWithColor(c, RGB(190, 110, 10).CGColor);
        } else {
            CGContextSetFillColorWithColor(c, RGB(200, 200, 204).CGColor);
            CGContextSetStrokeColorWithColor(c, RGB(160, 160, 166).CGColor);
        }
        CGContextSetLineWidth(c, 1);
        CGContextDrawPath(c, kCGPathFillStroke);
    });
}

UIImage *AGPlayDot(CGFloat d) {
    return AGImage(CGSizeMake(d, d), ^(CGContextRef c) {
        CGRect r = CGRectMake(1, 1, d - 2, d - 2);
        CGContextSaveGState(c);
        CGContextAddEllipseInRect(c, r);
        CGContextClip(c);
        const CGFloat loc[2] = {0, 1};
        AGGrad(c, r, [NSArray arrayWithObjects:RGB(120, 176, 246), RGB(30, 98, 205), nil], loc);
        AGGrad(c, CGRectMake(0, 0, d, d * 0.5), [NSArray arrayWithObjects:[UIColor colorWithWhite:1 alpha:0.45], [UIColor colorWithWhite:1 alpha:0.05], nil], loc);
        CGContextRestoreGState(c);
        CGContextSetStrokeColorWithColor(c, RGB(20, 60, 140).CGColor);
        CGContextSetLineWidth(c, 1);
        CGContextStrokeEllipseInRect(c, r);
        CGContextSetFillColorWithColor(c, [UIColor whiteColor].CGColor);
        CGContextBeginPath(c);
        CGContextMoveToPoint(c, d * 0.40, d * 0.28);
        CGContextAddLineToPoint(c, d * 0.74, d * 0.50);
        CGContextAddLineToPoint(c, d * 0.40, d * 0.72);
        CGContextClosePath(c);
        CGContextFillPath(c);
    });
}

UIImage *AGStopDot(CGFloat d) {
    return AGImage(CGSizeMake(d, d), ^(CGContextRef c) {
        CGRect r = CGRectMake(1, 1, d - 2, d - 2);
        CGContextSaveGState(c);
        CGContextAddEllipseInRect(c, r);
        CGContextClip(c);
        const CGFloat loc[2] = {0, 1};
        AGGrad(c, r, [NSArray arrayWithObjects:RGB(120, 176, 246), RGB(30, 98, 205), nil], loc);
        AGGrad(c, CGRectMake(0, 0, d, d * 0.5), [NSArray arrayWithObjects:[UIColor colorWithWhite:1 alpha:0.45], [UIColor colorWithWhite:1 alpha:0.05], nil], loc);
        CGContextRestoreGState(c);
        CGContextSetStrokeColorWithColor(c, RGB(20, 60, 140).CGColor);
        CGContextSetLineWidth(c, 1);
        CGContextStrokeEllipseInRect(c, r);
        CGContextSetFillColorWithColor(c, [UIColor whiteColor].CGColor);
        CGContextFillRect(c, CGRectMake(d * 0.32, d * 0.32, d * 0.36, d * 0.36));
    });
}

UIColor *AGLinen(void) {
    UIImage *im = AGImage(CGSizeMake(4, 4), ^(CGContextRef c) {
        CGContextSetFillColorWithColor(c, RGB(206, 203, 192).CGColor);
        CGContextFillRect(c, CGRectMake(0, 0, 4, 4));
        CGContextSetFillColorWithColor(c, RGB(196, 193, 182).CGColor);
        CGContextFillRect(c, CGRectMake(0, 0, 4, 1));
        CGContextFillRect(c, CGRectMake(0, 0, 1, 4));
    });
    return [UIColor colorWithPatternImage:im];
}

UIColor *AGDarkLinen(void) {
    UIImage *im = AGImage(CGSizeMake(4, 4), ^(CGContextRef c) {
        CGContextSetFillColorWithColor(c, RGB(46, 50, 56).CGColor);
        CGContextFillRect(c, CGRectMake(0, 0, 4, 4));
        CGContextSetFillColorWithColor(c, RGB(38, 42, 47).CGColor);
        CGContextFillRect(c, CGRectMake(0, 0, 4, 1));
        CGContextFillRect(c, CGRectMake(0, 0, 1, 4));
    });
    return [UIColor colorWithPatternImage:im];
}

UIImage *AGRoundedPortrait(UIImage *src, CGFloat d, NSString *initials) {
    return AGImage(CGSizeMake(d, d), ^(CGContextRef c) {
        CGRect r = CGRectMake(0, 0, d, d);
        CGFloat rad = d * 0.16;
        CGContextSaveGState(c);
        CGContextAddPath(c, RoundedPath(CGRectInset(r, 2, 2), rad));
        CGContextClip(c);
        if (src) {
            [src drawInRect:CGRectInset(r, 2, 2)];
        } else {
            const CGFloat loc[2] = {0, 1};
            AGGrad(c, r, [NSArray arrayWithObjects:RGB(120, 140, 170), RGB(60, 78, 110), nil], loc);
            [[UIColor whiteColor] set];
            UIFont *f = [UIFont boldSystemFontOfSize:d * 0.42];
            CGSize ts = [initials sizeWithFont:f];
            [initials drawInRect:CGRectMake(0, (d - ts.height) / 2, d, ts.height) withFont:f lineBreakMode:UILineBreakModeClip alignment:UITextAlignmentCenter];
        }
        CGContextRestoreGState(c);
        CGContextSetStrokeColorWithColor(c, [UIColor whiteColor].CGColor);
        CGContextSetLineWidth(c, 2);
        CGContextAddPath(c, RoundedPath(CGRectInset(r, 1.5, 1.5), rad));
        CGContextStrokePath(c);
        CGContextSetStrokeColorWithColor(c, [UIColor colorWithWhite:0 alpha:0.35].CGColor);
        CGContextSetLineWidth(c, 1);
        CGContextAddPath(c, RoundedPath(CGRectInset(r, 0.5, 0.5), rad + 1));
        CGContextStrokePath(c);
    });
}

// Перспективное преобразование: единичный квадрат слоя -> четырёхугольник (формулы Хекберта).
CATransform3D AGQuad(CGSize src, CGPoint p0, CGPoint p1, CGPoint p2, CGPoint p3) {
    double x0 = p0.x, y0 = p0.y, x1 = p1.x, y1 = p1.y, x2 = p2.x, y2 = p2.y, x3 = p3.x, y3 = p3.y;
    double dx1 = x1 - x2, dx2 = x3 - x2, dx3 = x0 - x1 + x2 - x3;
    double dy1 = y1 - y2, dy2 = y3 - y2, dy3 = y0 - y1 + y2 - y3;
    double a, b, d, e, g, h;
    if (fabs(dx3) < 1e-9 && fabs(dy3) < 1e-9) {
        a = x1 - x0; b = x2 - x1; d = y1 - y0; e = y2 - y1; g = 0; h = 0;
        // аффинный случай: u -> p1-p0, v -> p3-p0
        b = x3 - x0; e = y3 - y0;
    } else {
        double det = dx1 * dy2 - dx2 * dy1;
        if (fabs(det) < 1e-9) det = 1e-9;
        g = (dx3 * dy2 - dx2 * dy3) / det;
        h = (dx1 * dy3 - dx3 * dy1) / det;
        a = x1 - x0 + g * x1;
        b = x3 - x0 + h * x3;
        d = y1 - y0 + g * y1;
        e = y3 - y0 + h * y3;
    }
    double w = src.width, hh = src.height;
    CATransform3D m = CATransform3DIdentity;
    m.m11 = a / w;  m.m12 = d / w;  m.m14 = g / w;
    m.m21 = b / hh; m.m22 = e / hh; m.m24 = h / hh;
    m.m41 = x0;     m.m42 = y0;
    return m;
}

void AGPlaceQuad(CALayer *l, CGPoint p0, CGPoint p1, CGPoint p2, CGPoint p3) {
    CATransform3D m = AGQuad(l.bounds.size, p0, p1, p2, p3);
    // защита от NaN/бесконечности: такой слой лучше спрятать, чем отдать Core Animation
    const CGFloat v[8] = {m.m11, m.m12, m.m14, m.m21, m.m22, m.m24, m.m41, m.m42};
    for (int i = 0; i < 8; i++) if (!isfinite(v[i]) || fabs(v[i]) > 1e6) { l.hidden = YES; return; }
    l.transform = m;
}

NSString *AGPlural(NSInteger n, NSString *one, NSString *few, NSString *many) {
    NSInteger a = n % 100, b = n % 10;
    if (a >= 11 && a <= 14) return many;
    if (b == 1) return one;
    if (b >= 2 && b <= 4) return few;
    return many;
}

NSString *AGDuration(NSInteger ms) {
    NSInteger s = (ms + 500) / 1000;
    return [NSString stringWithFormat:@"%d мин %02d с", (int)(s / 60), (int)(s % 60)];
}

#pragma mark - каталог

@implementation AGCatalog
@synthesize composers;
+ (NSString *)dataPath:(NSString *)rel {
    return [[[NSBundle mainBundle] resourcePath] stringByAppendingPathComponent:[@"data" stringByAppendingPathComponent:rel]];
}
+ (AGCatalog *)shared {
    static AGCatalog *c = nil;
    if (!c) {
        c = [[AGCatalog alloc] init];
        NSData *d = [NSData dataWithContentsOfFile:[AGCatalog dataPath:@"catalog.json"]];
        id j = d ? [NSJSONSerialization JSONObjectWithData:d options:0 error:nil] : nil;
        c.composers = [j isKindOfClass:[NSArray class]] ? j : [NSArray array];
    }
    return c;
}
@end

#pragma mark - хранилище

@implementation AGStore
+ (NSInteger)intForKey:(NSString *)k def:(NSInteger)d {
    NSNumber *n = [[NSUserDefaults standardUserDefaults] objectForKey:k];
    return n ? [n integerValue] : d;
}
+ (void)setInt:(NSInteger)v forKey:(NSString *)k {
    [[NSUserDefaults standardUserDefaults] setObject:[NSNumber numberWithInteger:v] forKey:k];
    [[NSUserDefaults standardUserDefaults] synchronize];
}
+ (NSString *)key:(NSString *)p tid:(NSInteger)t diff:(NSInteger)d { return [NSString stringWithFormat:@"%@.%d.%d", p, (int)t, (int)d]; }
+ (NSInteger)bestScoreFor:(NSInteger)t diff:(NSInteger)d { return [self intForKey:[self key:@"sc" tid:t diff:d] def:0]; }
+ (NSInteger)bestAccFor:(NSInteger)t diff:(NSInteger)d { return [self intForKey:[self key:@"ac" tid:t diff:d] def:-1]; }
+ (NSInteger)starsFor:(NSInteger)t diff:(NSInteger)d { return [self intForKey:[self key:@"st" tid:t diff:d] def:0]; }
+ (void)saveScore:(NSInteger)score acc:(NSInteger)acc stars:(NSInteger)stars track:(NSInteger)t diff:(NSInteger)d {
    if (score > [self bestScoreFor:t diff:d]) [self setInt:score forKey:[self key:@"sc" tid:t diff:d]];
    if (acc > [self bestAccFor:t diff:d]) [self setInt:acc forKey:[self key:@"ac" tid:t diff:d]];
    if (stars > [self starsFor:t diff:d]) [self setInt:stars forKey:[self key:@"st" tid:t diff:d]];
}
+ (void)resetAll {
    NSUserDefaults *u = [NSUserDefaults standardUserDefaults];
    for (NSString *k in [[u dictionaryRepresentation] allKeys]) {
        if ([k hasPrefix:@"sc."] || [k hasPrefix:@"ac."] || [k hasPrefix:@"st."]) [u removeObjectForKey:k];
    }
    [u synchronize];
}
@end

#pragma mark - логика игры (правила как в личном Allegro: окна ±40/±80/±120 мс, 11 клавиш Pianista)

#define PERFECT 0.04f
#define GREAT 0.08f
#define GOOD 0.12f
#define CATCH 0.14f

static int cmpNotes(const void *a, const void *b) {
    const AGNote *x = a, *y = b;
    if (x->t < y->t) return -1;
    if (x->t > y->t) return 1;
    return x->key - y->key;
}

@implementation AGEngine
@synthesize onJudge;

- (id)initWithChart:(NSArray *)raw {
    if ((self = [super init])) {
        count = (int)[raw count];
        notes = calloc(count > 0 ? count : 1, sizeof(AGNote));
        int n = 0;
        for (NSArray *r in raw) {
            if ([r count] < 4) continue;
            AGNote *o = &notes[n++];
            o->t = [[r objectAtIndex:0] floatValue];
            int p = [[r objectAtIndex:1] intValue];
            o->key = p < 0 ? 0 : (p > 10 ? 10 : p);      // позиция 11 прижимается к краю, как в личном Allegro
            o->kind = [[r objectAtIndex:2] intValue];
            float dur = [[r objectAtIndex:3] floatValue];
            o->end = (o->kind == 1 && dur > 0) ? o->t + dur : o->t;
        }
        count = n;
        qsort(notes, count, sizeof(AGNote), cmpNotes);
        memset(&st, 0, sizeof(st));
        st.total = count;
        float last = 0;
        for (int i = 0; i < count; i++) {
            if (notes[i].end > last) last = notes[i].end;
            if (notes[i].kind == 2) st.slides++;
        }
        endT = last;
    }
    return self;
}

- (void)dealloc { free(notes); }

- (void)addScore:(int)v {
    int c = st.combo > 100 ? 100 : st.combo;
    st.score += (int)(v * (1.0 + c / 50.0));
}

- (void)breakCombo { st.combo = 0; }

- (void)hit:(int)i dt:(float)dt {
    AGNote *n = &notes[i];
    n->state = (n->kind == 1 && n->end > n->t) ? 1 : 2;
    float a = fabsf(dt);
    int grade;
    if (a <= PERFECT) { st.p++; grade = 0; }
    else if (a <= GREAT) { st.gt++; grade = 1; }
    else { st.g++; grade = 2; }
    st.combo++;
    if (st.combo > st.maxCombo) st.maxCombo = st.combo;
    [self addScore:(grade == 0 ? 100 : (grade == 1 ? 80 : 60))];
    if (n->kind != 2 && onJudge) onJudge(grade, n->key, st.combo);
}

- (void)miss:(int)i {
    AGNote *n = &notes[i];
    n->state = 2;
    n->missed = 1;
    st.m++;
    [self breakCombo];
    if (onJudge) onJudge(3, n->key, 0);
}

- (void)judgeTime:(float)ct {
    for (int i = first; i < count; i++) {
        AGNote *n = &notes[i];
        if (n->t > ct + CATCH + 0.05f) break;
        if (n->state == 1) {
            if (ct >= n->end) { n->state = 2; st.holdOK++; [self addScore:40]; }
            else if (held[n->key] <= 0 && ct < n->end - 0.15f) { n->state = 2; [self breakCombo]; }
            continue;
        }
        if (n->state != 0) continue;
        if (n->kind == 2) {
            if (fabsf(n->t - ct) <= GOOD && held[n->key] > 0) {
                st.slideHit++;
                [self hit:i dt:fminf(fabsf(n->t - ct), GREAT)];
            } else if (ct > n->t + GOOD) {
                [self miss:i];
            }
        } else if (ct > n->t + GOOD) {
            [self miss:i];
        }
    }
    while (first < count && notes[first].state == 2) first++;
}

- (void)press:(int)key at:(float)ct {
    if (key < 0 || key > 10) return;
    held[key]++;
    int best = -1;
    float bd = 9;
    for (int i = first; i < count; i++) {
        AGNote *n = &notes[i];
        if (n->t > ct + CATCH + 0.02f) break;
        if (n->state != 0 || n->kind == 2 || n->key != key) continue;
        float d = fabsf(n->t - ct);
        if (d <= CATCH && d < bd) { bd = d; best = i; }
    }
    if (best >= 0) {
        float bt = notes[best].t;
        [self hit:best dt:ct - bt];
        // две ноты Pianista на одной клавише в один момент берутся одним нажатием
        for (int i = first; i < count; i++) {
            AGNote *q = &notes[i];
            if (q->t > bt + 0.012f) break;
            if (i != best && q->state == 0 && q->kind != 2 && fabsf(q->t - bt) <= 0.012f && q->key == key) [self hit:i dt:ct - q->t];
        }
    } else {
        [self judgeTime:ct];   // нажатие могло попасть в точку глиссандо
    }
}

- (void)liftKey:(int)key {
    if (key >= 0 && key <= 10 && held[key] > 0) held[key]--;
}
@end
