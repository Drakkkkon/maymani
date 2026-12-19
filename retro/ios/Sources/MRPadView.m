#import "MRPadView.h"
#import "MREmu.h"
#import <QuartzCore/QuartzCore.h>

// Номера кнопок libretro (RETRO_DEVICE_ID_JOYPAD_*)
enum { PB = 0, PY = 1, PSEL = 2, PSTART = 3, PUP = 4, PDOWN = 5, PLEFT = 6, PRIGHT = 7, PA = 8, PX = 9, PL = 10, PR = 11, PL2 = 12, PR2 = 13 };

typedef struct { int bit; CGPoint c; float r; float w; float h; const char *label; } Btn;   // w>0: прямоугольная

@implementation MRPadView {
    Btn _b[16];
    int _n;
    CGPoint _dc; float _dr; BOOL _hasDpad;
    unsigned _mask;
    NSMutableSet *_touches;
}
@synthesize layout = _layout, padArea = _padArea, opacity = _opacity;

- (id)initWithFrame:(CGRect)f {
    if ((self = [super initWithFrame:f])) {
        self.backgroundColor = [UIColor clearColor];
        self.multipleTouchEnabled = YES;
        self.opaque = NO;
        _touches = [NSMutableSet set];
        _opacity = 0.55f;
        _layout = @"ab";
    }
    return self;
}

- (void)setLayout:(NSString *)l { _layout = [l copy]; [self setNeedsLayout]; [self setNeedsDisplay]; }
- (void)setPadArea:(CGRect)r { _padArea = r; [self setNeedsLayout]; [self setNeedsDisplay]; }
- (void)setOpacity:(float)o { _opacity = o; [self setNeedsDisplay]; }

- (void)add:(int)bit x:(float)x y:(float)y r:(float)r label:(const char *)l {
    if (_n >= 16) return;
    _b[_n].bit = bit; _b[_n].c = CGPointMake(x, y); _b[_n].r = r; _b[_n].w = 0; _b[_n].h = 0; _b[_n].label = l; _n++;
}
- (void)addPill:(int)bit x:(float)x y:(float)y w:(float)w h:(float)h label:(const char *)l {
    if (_n >= 16) return;
    _b[_n].bit = bit; _b[_n].c = CGPointMake(x, y); _b[_n].r = h / 2; _b[_n].w = w; _b[_n].h = h; _b[_n].label = l; _n++;
}

- (void)layoutSubviews {
    _n = 0;
    CGRect a = CGRectIsEmpty(_padArea) ? self.bounds : _padArea;
    BOOL land = a.size.width > a.size.height;
    float minX = CGRectGetMinX(a), maxX = CGRectGetMaxX(a), maxY = CGRectGetMaxY(a), minY = CGRectGetMinY(a);
    float cy = maxY - (land ? 150 : 170);
    _hasDpad = YES;
    _dc = CGPointMake(minX + 130, cy);
    _dr = 78;
    NSString *L = _layout;
    float bx = maxX - 140, by = cy;      // центр правого блока кнопок
    float s = 64;
    if ([L isEqualToString:@"snes"] || [L isEqualToString:@"arc"] || [L isEqualToString:@"psx"]) {
        BOOL ps = [L isEqualToString:@"psx"];
        float d = 62;
        [self add:PX x:bx y:by - d r:34 label:ps ? "#t" : "X"];
        [self add:PB x:bx y:by + d r:34 label:ps ? "#x" : "B"];
        [self add:PY x:bx - d y:by r:34 label:ps ? "#s" : "Y"];
        [self add:PA x:bx + d y:by r:34 label:ps ? "#o" : "A"];
        float sy = minY + (land ? 70 : 24);
        [self addPill:PL x:minX + 80 y:sy w:120 h:42 label:ps ? "L1" : "L"];
        [self addPill:PR x:maxX - 80 y:sy w:120 h:42 label:ps ? "R1" : "R"];
        if (ps) { [self addPill:PL2 x:minX + 80 y:sy + 52 w:120 h:42 label:"L2"]; [self addPill:PR2 x:maxX - 80 y:sy + 52 w:120 h:42 label:"R2"]; }
    } else if ([L isEqualToString:@"gba"]) {
        [self add:PB x:bx - s * 0.65f y:by + s * 0.3f r:38 label:"B"];
        [self add:PA x:bx + s * 0.65f y:by - s * 0.3f r:38 label:"A"];
        float sy = minY + (land ? 70 : 24);
        [self addPill:PL x:minX + 80 y:sy w:120 h:42 label:"L"];
        [self addPill:PR x:maxX - 80 y:sy w:120 h:42 label:"R"];
    } else if ([L isEqualToString:@"md"]) {
        [self add:PY x:bx - 92 y:by + 18 r:34 label:"A"];
        [self add:PB x:bx y:by - 4 r:34 label:"B"];
        [self add:PA x:bx + 92 y:by - 26 r:34 label:"C"];
    } else if ([L isEqualToString:@"single"]) {
        [self add:PB x:bx y:by r:46 label:"FIRE"];
    } else { // ab: A справа, B слева
        [self add:PB x:bx - s * 0.65f y:by + s * 0.3f r:38 label:"B"];
        [self add:PA x:bx + s * 0.65f y:by - s * 0.3f r:38 label:"A"];
    }
    float mx = (minX + maxX) / 2, my = maxY - 44;
    [self addPill:PSEL x:mx - 66 y:my w:112 h:34 label:"Select"];
    [self addPill:PSTART x:mx + 66 y:my w:112 h:34 label:"Start"];
    [self setNeedsDisplay];
}

- (BOOL)pointInside:(CGPoint)p withEvent:(UIEvent *)e { return YES; }

- (unsigned)maskForPoint:(CGPoint)p {
    unsigned m = 0;
    if (_hasDpad) {
        float dx = p.x - _dc.x, dy = p.y - _dc.y, d = sqrtf(dx * dx + dy * dy);
        if (d < _dr * 1.5f && d > _dr * 0.22f) {
            float nx = dx / d, ny = dy / d;
            if (nx > 0.40f) m |= 1u << PRIGHT;
            if (nx < -0.40f) m |= 1u << PLEFT;
            if (ny > 0.40f) m |= 1u << PDOWN;
            if (ny < -0.40f) m |= 1u << PUP;
        }
    }
    for (int i = 0; i < _n; i++) {
        float dx = p.x - _b[i].c.x, dy = p.y - _b[i].c.y;
        if (_b[i].w > 0) { if (fabsf(dx) < _b[i].w / 2 + 12 && fabsf(dy) < _b[i].h / 2 + 12) m |= 1u << _b[i].bit; }
        else if (dx * dx + dy * dy < (_b[i].r + 14) * (_b[i].r + 14)) m |= 1u << _b[i].bit;
    }
    return m;
}

- (void)recompute {
    unsigned m = 0;
    for (UITouch *t in _touches) m |= [self maskForPoint:[t locationInView:self]];
    if (m != _mask) {
        _mask = m;
        [[MREmu shared] setPadMask:m];
        [self setNeedsDisplay];
    }
}

- (void)touchesBegan:(NSSet *)ts withEvent:(UIEvent *)e { [_touches unionSet:ts]; [self recompute]; }
- (void)touchesMoved:(NSSet *)ts withEvent:(UIEvent *)e { [self recompute]; }
- (void)touchesEnded:(NSSet *)ts withEvent:(UIEvent *)e { [_touches minusSet:ts]; [self recompute]; }
- (void)touchesCancelled:(NSSet *)ts withEvent:(UIEvent *)e { [_touches minusSet:ts]; [self recompute]; }

- (void)drawRect:(CGRect)rect {
    CGContextRef g = UIGraphicsGetCurrentContext();
    float al = _opacity;
    // крестовина
    if (_hasDpad) {
        float r = _dr;
        CGContextSetRGBFillColor(g, 0.1f, 0.1f, 0.12f, al * 0.7f);
        CGContextFillEllipseInRect(g, CGRectMake(_dc.x - r, _dc.y - r, r * 2, r * 2));
        CGContextSetRGBStrokeColor(g, 1, 1, 1, al * 0.6f);
        CGContextSetLineWidth(g, 2);
        CGContextStrokeEllipseInRect(g, CGRectMake(_dc.x - r, _dc.y - r, r * 2, r * 2));
        struct { int bit; float dx, dy; } dirs[4] = { { PUP, 0, -1 }, { PDOWN, 0, 1 }, { PLEFT, -1, 0 }, { PRIGHT, 1, 0 } };
        for (int i = 0; i < 4; i++) {
            BOOL on = (_mask >> dirs[i].bit) & 1;
            float tx = _dc.x + dirs[i].dx * r * 0.58f, ty = _dc.y + dirs[i].dy * r * 0.58f;
            CGContextSetRGBFillColor(g, 1, 1, 1, on ? al + 0.35f : al);
            CGContextBeginPath(g);
            float px = -dirs[i].dy, py = dirs[i].dx;
            CGContextMoveToPoint(g, tx + dirs[i].dx * 14, ty + dirs[i].dy * 14);
            CGContextAddLineToPoint(g, tx - dirs[i].dx * 10 + px * 14, ty - dirs[i].dy * 10 + py * 14);
            CGContextAddLineToPoint(g, tx - dirs[i].dx * 10 - px * 14, ty - dirs[i].dy * 10 - py * 14);
            CGContextClosePath(g);
            CGContextFillPath(g);
        }
    }
    UIFont *f = [UIFont boldSystemFontOfSize:20];
    for (int i = 0; i < _n; i++) {
        BOOL on = (_mask >> _b[i].bit) & 1;
        CGRect rc;
        if (_b[i].w > 0) rc = CGRectMake(_b[i].c.x - _b[i].w / 2, _b[i].c.y - _b[i].h / 2, _b[i].w, _b[i].h);
        else rc = CGRectMake(_b[i].c.x - _b[i].r, _b[i].c.y - _b[i].r, _b[i].r * 2, _b[i].r * 2);
        CGContextSetRGBFillColor(g, on ? 0.35f : 0.1f, on ? 0.6f : 0.1f, on ? 0.95f : 0.12f, al * (on ? 1.1f : 0.75f));
        if (_b[i].w > 0) {
            UIBezierPath *p = [UIBezierPath bezierPathWithRoundedRect:rc cornerRadius:rc.size.height / 2];
            [p fill];
            CGContextSetRGBStrokeColor(g, 1, 1, 1, al * 0.6f); CGContextSetLineWidth(g, 2);
            [p stroke];
        } else {
            CGContextFillEllipseInRect(g, rc);
            CGContextSetRGBStrokeColor(g, 1, 1, 1, al * 0.6f); CGContextSetLineWidth(g, 2);
            CGContextStrokeEllipseInRect(g, rc);
        }
        CGContextSetRGBFillColor(g, 1, 1, 1, MIN(1.0f, al + 0.3f));
        if (_b[i].label[0] == '#') {      // знаки PlayStation
            float cx = rc.origin.x + rc.size.width / 2, cy = rc.origin.y + rc.size.height / 2, k = 12;
            CGContextSetRGBStrokeColor(g, 1, 1, 1, MIN(1.0f, al + 0.3f)); CGContextSetLineWidth(g, 3.5f);
            switch (_b[i].label[1]) {
                case 'x': CGContextMoveToPoint(g, cx - k, cy - k); CGContextAddLineToPoint(g, cx + k, cy + k);
                          CGContextMoveToPoint(g, cx + k, cy - k); CGContextAddLineToPoint(g, cx - k, cy + k); CGContextStrokePath(g); break;
                case 'o': CGContextStrokeEllipseInRect(g, CGRectMake(cx - k, cy - k, 2 * k, 2 * k)); break;
                case 's': CGContextStrokeRect(g, CGRectMake(cx - k, cy - k, 2 * k, 2 * k)); break;
                default:  CGContextMoveToPoint(g, cx, cy - k - 1); CGContextAddLineToPoint(g, cx + k + 1, cy + k - 1);
                          CGContextAddLineToPoint(g, cx - k - 1, cy + k - 1); CGContextClosePath(g); CGContextStrokePath(g);
            }
            continue;
        }
        NSString *lab = [NSString stringWithUTF8String:_b[i].label];
        UIFont *ff = _b[i].w > 0 ? [UIFont boldSystemFontOfSize:15] : f;
        CGSize sz = [lab sizeWithFont:ff];
        [lab drawInRect:CGRectMake(rc.origin.x, rc.origin.y + (rc.size.height - sz.height) / 2, rc.size.width, sz.height) withFont:ff lineBreakMode:UILineBreakModeClip alignment:UITextAlignmentCenter];
    }
}
@end
