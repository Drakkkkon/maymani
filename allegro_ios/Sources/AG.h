// Аллегро для iPad 1 (iOS 5.1.1): общие помощники — рисование, перспектива, каталог, результаты.
#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#import <AVFoundation/AVFoundation.h>

#define AG_W 1024.0
#define AG_H 768.0

// --- рисование ---
UIImage *AGImage(CGSize size, void (^draw)(CGContextRef c));
void AGGrad(CGContextRef c, CGRect r, NSArray *colors, const CGFloat *locs);   // сверху вниз
UIImage *AGGlossButton(CGSize size, CGFloat radius, UIColor *top, UIColor *bot);
UIImage *AGStar(CGFloat size, BOOL filled);
UIImage *AGPlayDot(CGFloat d);
UIImage *AGStopDot(CGFloat d);
UIColor *AGLinen(void);
UIColor *AGDarkLinen(void);
UIImage *AGRoundedPortrait(UIImage *src, CGFloat d, NSString *initials);
CATransform3D AGQuad(CGSize src, CGPoint p0, CGPoint p1, CGPoint p2, CGPoint p3);   // TL TR BR BL
void AGPlaceQuad(CALayer *l, CGPoint p0, CGPoint p1, CGPoint p2, CGPoint p3);
NSString *AGPlural(NSInteger n, NSString *one, NSString *few, NSString *many);
NSString *AGDuration(NSInteger ms);

// --- каталог ---
@interface AGCatalog : NSObject
@property (nonatomic, strong) NSArray *composers;   // [{name, portrait, tracks:[{id,title,long,ms}]}]
+ (AGCatalog *)shared;
+ (NSString *)dataPath:(NSString *)rel;
@end

// --- результаты и настройки ---
@interface AGStore : NSObject
+ (NSInteger)intForKey:(NSString *)k def:(NSInteger)d;
+ (void)setInt:(NSInteger)v forKey:(NSString *)k;
+ (NSInteger)bestScoreFor:(NSInteger)tid diff:(NSInteger)d;
+ (NSInteger)bestAccFor:(NSInteger)tid diff:(NSInteger)d;     // -1 если не играли
+ (NSInteger)starsFor:(NSInteger)tid diff:(NSInteger)d;
+ (void)saveScore:(NSInteger)score acc:(NSInteger)acc stars:(NSInteger)stars track:(NSInteger)tid diff:(NSInteger)d;
+ (void)resetAll;
@end

// --- логика игры ---
typedef struct {
    float t, end;
    int kind;      // 0 тап, 1 удержание, 2 глиссандо
    int key;       // 0..10
    int state;     // 0 ждёт, 1 держится, 2 готово
    int missed;
} AGNote;

typedef struct { int p, gt, g, m, combo, maxCombo, score, total, holdOK, slideHit, slides; } AGStats;

@interface AGEngine : NSObject {
@public
    AGNote *notes;
    int count;
    int first;
    int held[11];
    AGStats st;
    float endT;
}
@property (nonatomic, copy) void (^onJudge)(int grade, int key, int combo);   // 0 идеально 1 отлично 2 хорошо 3 промах
- (id)initWithChart:(NSArray *)raw;
- (void)press:(int)key at:(float)ct;
- (void)liftKey:(int)key;
- (void)judgeTime:(float)ct;
@end
