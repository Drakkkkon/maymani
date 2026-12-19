#import "MCReader.h"
#import "MCStore.h"
#import <QuartzCore/QuartzCore.h>

#pragma mark - миниатюры страниц и закладок (во всплывающем окне)

@interface MCThumbButton : UIButton
@property (nonatomic, assign) NSInteger page;
@end
@implementation MCThumbButton
@synthesize page = _page;
@end

@interface MCThumbsController : UIViewController <UITableViewDataSource, UITableViewDelegate>
@property (nonatomic, copy) void (^onSelect)(NSInteger page);
- (id)initWithBook:(MCBook *)b current:(NSInteger)cur;
@end

@implementation MCThumbsController {
    MCBook *_book; NSInteger _cur;
    UITableView *_table; UISegmentedControl *_seg; UILabel *_empty;
    NSArray *_pages;
    NSCache *_thumbs; dispatch_queue_t _q;
}
@synthesize onSelect = _onSelect;

- (id)initWithBook:(MCBook *)b current:(NSInteger)cur {
    if ((self = [super init])) {
        _book = b; _cur = cur; _thumbs = [[NSCache alloc] init]; _thumbs.countLimit = 60;
        _q = dispatch_queue_create("kz.drakkkkon.comics.thumbs", DISPATCH_QUEUE_SERIAL);
        self.contentSizeForViewInPopover = CGSizeMake(452, 560);
    }
    return self;
}
- (void)loadView {
    UIView *v = [[UIView alloc] initWithFrame:CGRectMake(0, 0, 452, 560)]; v.backgroundColor = [UIColor whiteColor];
    UIToolbar *tb = [[UIToolbar alloc] initWithFrame:CGRectMake(0, 0, 452, 44)]; tb.autoresizingMask = UIViewAutoresizingFlexibleWidth;
    _seg = [[UISegmentedControl alloc] initWithItems:[NSArray arrayWithObjects:@"Страницы", @"Закладки", nil]];
    _seg.segmentedControlStyle = UISegmentedControlStyleBar; _seg.frame = CGRectMake(0, 0, 240, 30); _seg.selectedSegmentIndex = 0;
    [_seg addTarget:self action:@selector(segChanged) forControlEvents:UIControlEventValueChanged];
    tb.items = [NSArray arrayWithObjects:[[UIBarButtonItem alloc] initWithBarButtonSystemItem:UIBarButtonSystemItemFlexibleSpace target:nil action:nil],
                [[UIBarButtonItem alloc] initWithCustomView:_seg], [[UIBarButtonItem alloc] initWithBarButtonSystemItem:UIBarButtonSystemItemFlexibleSpace target:nil action:nil], nil];
    [v addSubview:tb];
    _table = [[UITableView alloc] initWithFrame:CGRectMake(0, 44, 452, 516) style:UITableViewStylePlain];
    _table.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight; _table.dataSource = self; _table.delegate = self;
    _table.separatorStyle = UITableViewCellSeparatorStyleNone; _table.rowHeight = 158;
    [v addSubview:_table];
    _empty = [[UILabel alloc] initWithFrame:CGRectMake(20, 200, 412, 80)]; _empty.numberOfLines = 0; _empty.textAlignment = UITextAlignmentCenter;
    _empty.textColor = [UIColor grayColor]; _empty.backgroundColor = [UIColor clearColor]; _empty.text = @"Закладок нет.\nНажмите «Закладка» на панели, чтобы отметить страницу."; _empty.hidden = YES;
    [v addSubview:_empty];
    self.view = v;
    [self segChanged];
}
- (void)segChanged {
    NSMutableArray *a = [NSMutableArray array];
    if (_seg.selectedSegmentIndex == 0) { for (NSInteger i = 0; i < [_book pageCount]; i++) [a addObject:[NSNumber numberWithInteger:i]]; }
    else a = [NSMutableArray arrayWithArray:[MCStore.shared bookmarksOfBook:_book]];
    _pages = a; _empty.hidden = !([_pages count] == 0 && _seg.selectedSegmentIndex == 1);
    [_table reloadData];
}
- (void)viewDidAppear:(BOOL)animated {
    [super viewDidAppear:animated];
    if (_seg.selectedSegmentIndex == 0 && _cur / 4 < (NSInteger)[_table numberOfRowsInSection:0])
        [_table scrollToRowAtIndexPath:[NSIndexPath indexPathForRow:_cur / 4 inSection:0] atScrollPosition:UITableViewScrollPositionMiddle animated:NO];
}
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return (NSInteger)(([_pages count] + 3) / 4); }
- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    UITableViewCell *c = [t dequeueReusableCellWithIdentifier:@"r"];
    if (!c) {
        c = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:@"r"]; c.selectionStyle = UITableViewCellSelectionStyleNone;
        for (int i = 0; i < 4; i++) {
            MCThumbButton *b = [MCThumbButton buttonWithType:UIButtonTypeCustom]; b.frame = CGRectMake(10 + i * 108, 6, 100, 130); b.tag = 100 + i;
            b.imageView.contentMode = UIViewContentModeScaleAspectFit; b.backgroundColor = [UIColor colorWithWhite:0.93f alpha:1];
            b.layer.borderColor = [UIColor colorWithRed:0.1f green:0.45f blue:0.95f alpha:1].CGColor;
            [b addTarget:self action:@selector(picked:) forControlEvents:UIControlEventTouchUpInside];
            [c.contentView addSubview:b];
            UILabel *l = [[UILabel alloc] initWithFrame:CGRectMake(10 + i * 108, 137, 100, 16)]; l.tag = 200 + i; l.font = [UIFont systemFontOfSize:12];
            l.textAlignment = UITextAlignmentCenter; l.textColor = [UIColor darkGrayColor]; l.backgroundColor = [UIColor clearColor]; [c.contentView addSubview:l];
        }
    }
    for (int i = 0; i < 4; i++) {
        MCThumbButton *b = (MCThumbButton *)[c.contentView viewWithTag:100 + i]; UILabel *l = (UILabel *)[c.contentView viewWithTag:200 + i];
        NSUInteger idx = (NSUInteger)ip.row * 4 + i;
        if (idx >= [_pages count]) { b.hidden = YES; l.hidden = YES; b.page = -1; continue; }
        b.hidden = NO; l.hidden = NO;
        NSInteger p = [[_pages objectAtIndex:idx] integerValue];
        b.page = p; l.text = [NSString stringWithFormat:@"%ld", (long)p + 1];
        b.layer.borderWidth = (p == _cur) ? 3 : 0;
        UIImage *im = [_thumbs objectForKey:[NSNumber numberWithInteger:p]];
        [b setImage:im forState:UIControlStateNormal];
        if (!im) {
            dispatch_async(_q, ^{
                @autoreleasepool {
                    UIImage *img = [_thumbs objectForKey:[NSNumber numberWithInteger:p]] ?: [_book imageForPage:p maxPixel:220];
                    if (!img) return;
                    [_thumbs setObject:img forKey:[NSNumber numberWithInteger:p]];
                    dispatch_async(dispatch_get_main_queue(), ^{ if (b.page == p) [b setImage:img forState:UIControlStateNormal]; });
                }
            });
        }
    }
    return c;
}
- (void)picked:(MCThumbButton *)b { if (b.page >= 0 && _onSelect) _onSelect(b.page); }
@end

#pragma mark - яркость

@interface MCBrightController : UIViewController
@property (nonatomic, copy) void (^onChange)(void);
@end
@implementation MCBrightController {
    UISlider *_b, *_w; UILabel *_bl;
}
@synthesize onChange = _onChange;
- (id)init { if ((self = [super init])) self.contentSizeForViewInPopover = CGSizeMake(320, 170); return self; }
- (void)loadView {
    UIView *v = [[UIView alloc] initWithFrame:CGRectMake(0, 0, 320, 170)]; v.backgroundColor = [UIColor colorWithWhite:0.96f alpha:1];
    UILabel *l1 = [[UILabel alloc] initWithFrame:CGRectMake(16, 12, 288, 20)]; l1.text = @"Яркость экрана"; l1.backgroundColor = [UIColor clearColor]; l1.font = [UIFont boldSystemFontOfSize:15]; [v addSubview:l1];
    _b = [[UISlider alloc] initWithFrame:CGRectMake(16, 38, 288, 24)]; _b.minimumValue = 0.05f; _b.maximumValue = 1;
    _b.value = MCStore.shared.brightness < 0 ? [UIScreen mainScreen].brightness : MCStore.shared.brightness;
    [_b addTarget:self action:@selector(changed) forControlEvents:UIControlEventValueChanged]; [v addSubview:_b];
    UILabel *l2 = [[UILabel alloc] initWithFrame:CGRectMake(16, 74, 288, 20)]; l2.text = @"Тёплый тон (меньше синего)"; l2.backgroundColor = [UIColor clearColor]; l2.font = [UIFont boldSystemFontOfSize:15]; [v addSubview:l2];
    _w = [[UISlider alloc] initWithFrame:CGRectMake(16, 100, 288, 24)]; _w.minimumValue = 0; _w.maximumValue = 1; _w.value = MCStore.shared.warm;
    [_w addTarget:self action:@selector(changed) forControlEvents:UIControlEventValueChanged]; [v addSubview:_w];
    UIButton *sys = [UIButton buttonWithType:UIButtonTypeRoundedRect]; sys.frame = CGRectMake(16, 130, 288, 30);
    [sys setTitle:@"Яркость как в системе" forState:UIControlStateNormal]; [sys addTarget:self action:@selector(sysBright) forControlEvents:UIControlEventTouchUpInside]; [v addSubview:sys];
    self.view = v;
}
- (void)changed { MCStore.shared.brightness = _b.value; MCStore.shared.warm = _w.value; if (_onChange) _onChange(); }
- (void)sysBright { MCStore.shared.brightness = -1; if (_onChange) _onChange(); }
@end

#pragma mark - читалка

@implementation MCReaderController {
    MCBook *_book;
    NSInteger _n, _cur;
    NSArray *_shown;
    BOOL _ready, _bars, _closing;
    UIView *_stage; UIScrollView *_scroll; UIImageView *_img; UIView *_warm;
    UIActivityIndicatorView *_spin;
    UINavigationBar *_nav; UIToolbar *_tool; UISlider *_slider; UILabel *_pill, *_toast;
    UIBarButtonItem *_bmBtn;
    NSMutableDictionary *_cache;
    dispatch_queue_t _q, _pq;
    int _token;
    UIPopoverController *_pop;
    float _origBright;
    NSTimeInterval _lastTapT; CGPoint _lastTapP;
    BOOL _centerPending;
    CGSize _imgSize, _fitBounds;
}

- (id)initWithBook:(MCBook *)b {
    if ((self = [super init])) {
        _book = b; _cache = [NSMutableDictionary dictionary];
        _q = dispatch_queue_create("kz.drakkkkon.comics.page", DISPATCH_QUEUE_SERIAL);
        _pq = dispatch_queue_create("kz.drakkkkon.comics.prefetch", DISPATCH_QUEUE_SERIAL);
    }
    return self;
}
- (void)dealloc { [[NSNotificationCenter defaultCenter] removeObserver:self]; }

- (UIColor *)bgColor {
    switch (MCStore.shared.background) { case 1: return [UIColor colorWithWhite:0.22f alpha:1]; case 2: return [UIColor whiteColor]; default: return [UIColor blackColor]; }
}

- (void)loadView {
    UIView *root = [[UIView alloc] initWithFrame:CGRectMake(0, 0, 768, 1024)];
    root.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight; root.backgroundColor = [self bgColor];
    self.view = root;
}

- (void)viewDidLoad {
    [super viewDidLoad];
    CGRect b = self.view.bounds;
    _stage = [[UIView alloc] initWithFrame:b]; _stage.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight; _stage.backgroundColor = [self bgColor];
    [self.view addSubview:_stage];
    _scroll = [[UIScrollView alloc] initWithFrame:b]; _scroll.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
    _scroll.delegate = self; _scroll.minimumZoomScale = 1; _scroll.maximumZoomScale = 3; _scroll.showsHorizontalScrollIndicator = NO; _scroll.showsVerticalScrollIndicator = NO;
    _scroll.bouncesZoom = YES; _scroll.backgroundColor = [UIColor clearColor]; _scroll.decelerationRate = UIScrollViewDecelerationRateFast;
    [_stage addSubview:_scroll];
    _img = [[UIImageView alloc] init]; _img.userInteractionEnabled = NO; [_scroll addSubview:_img];
    _warm = [[UIView alloc] initWithFrame:b]; _warm.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
    _warm.userInteractionEnabled = NO; _warm.backgroundColor = [UIColor colorWithRed:1 green:0.55f blue:0.1f alpha:1]; [self.view addSubview:_warm];
    [self applyWarm];
    _spin = [[UIActivityIndicatorView alloc] initWithActivityIndicatorStyle:UIActivityIndicatorViewStyleWhiteLarge];
    _spin.center = CGPointMake(b.size.width / 2, b.size.height / 2); _spin.autoresizingMask = UIViewAutoresizingFlexibleLeftMargin | UIViewAutoresizingFlexibleRightMargin | UIViewAutoresizingFlexibleTopMargin | UIViewAutoresizingFlexibleBottomMargin;
    _spin.hidesWhenStopped = YES; [self.view addSubview:_spin]; [_spin startAnimating];

    UITapGestureRecognizer *tap = [[UITapGestureRecognizer alloc] initWithTarget:self action:@selector(tapped:)]; tap.delegate = self;
    [_stage addGestureRecognizer:tap];
    UISwipeGestureRecognizer *sl = [[UISwipeGestureRecognizer alloc] initWithTarget:self action:@selector(swiped:)]; sl.direction = UISwipeGestureRecognizerDirectionLeft; sl.delegate = self; [_stage addGestureRecognizer:sl];
    UISwipeGestureRecognizer *sr = [[UISwipeGestureRecognizer alloc] initWithTarget:self action:@selector(swiped:)]; sr.direction = UISwipeGestureRecognizerDirectionRight; sr.delegate = self; [_stage addGestureRecognizer:sr];

    // верхняя панель
    _nav = [[UINavigationBar alloc] initWithFrame:CGRectMake(0, 0, b.size.width, 44)]; _nav.barStyle = UIBarStyleBlack; _nav.translucent = YES;
    _nav.autoresizingMask = UIViewAutoresizingFlexibleWidth;
    UINavigationItem *it = [[UINavigationItem alloc] initWithTitle:_book.title];
    it.leftBarButtonItem = [[UIBarButtonItem alloc] initWithTitle:@"‹ Библиотека" style:UIBarButtonItemStyleBordered target:self action:@selector(closeReader)];
    it.rightBarButtonItem = [[UIBarButtonItem alloc] initWithTitle:@"Готово" style:UIBarButtonItemStyleDone target:self action:@selector(closeReader)];
    [_nav pushNavigationItem:it animated:NO];
    [self.view addSubview:_nav];
    // нижняя панель
    _tool = [[UIToolbar alloc] initWithFrame:CGRectMake(0, b.size.height - 44, b.size.width, 44)]; _tool.barStyle = UIBarStyleBlack; _tool.translucent = YES;
    _tool.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleTopMargin;
    _slider = [[UISlider alloc] initWithFrame:CGRectMake(0, 0, 300, 30)]; _slider.minimumValue = 0; _slider.maximumValue = 1; _slider.continuous = YES;
    [_slider addTarget:self action:@selector(sliderMoved) forControlEvents:UIControlEventValueChanged];
    [_slider addTarget:self action:@selector(sliderDone) forControlEvents:UIControlEventTouchUpInside | UIControlEventTouchUpOutside];
    _bmBtn = [[UIBarButtonItem alloc] initWithTitle:@"Закладка" style:UIBarButtonItemStyleBordered target:self action:@selector(toggleBookmark)];
    UIBarButtonItem *flex = [[UIBarButtonItem alloc] initWithBarButtonSystemItem:UIBarButtonSystemItemFlexibleSpace target:nil action:nil];
    _tool.items = [NSArray arrayWithObjects:
        [[UIBarButtonItem alloc] initWithTitle:@"Страницы" style:UIBarButtonItemStyleBordered target:self action:@selector(showPages:)], flex,
        [[UIBarButtonItem alloc] initWithCustomView:_slider], flex, _bmBtn,
        [[UIBarButtonItem alloc] initWithTitle:@"Вид" style:UIBarButtonItemStyleBordered target:self action:@selector(showView:)],
        [[UIBarButtonItem alloc] initWithTitle:@"Яркость" style:UIBarButtonItemStyleBordered target:self action:@selector(showBright:)], nil];
    [self.view addSubview:_tool];
    _pill = [[UILabel alloc] init]; _pill.backgroundColor = [UIColor colorWithWhite:0 alpha:0.7f]; _pill.textColor = [UIColor whiteColor]; _pill.font = [UIFont boldSystemFontOfSize:14];
    _pill.textAlignment = UITextAlignmentCenter; _pill.layer.cornerRadius = 13; _pill.alpha = 0; _pill.autoresizingMask = UIViewAutoresizingFlexibleLeftMargin | UIViewAutoresizingFlexibleRightMargin | UIViewAutoresizingFlexibleTopMargin;
    [self.view addSubview:_pill];
    _toast = [[UILabel alloc] init]; _toast.backgroundColor = [UIColor colorWithWhite:0 alpha:0.8f]; _toast.textColor = [UIColor whiteColor]; _toast.font = [UIFont systemFontOfSize:16];
    _toast.textAlignment = UITextAlignmentCenter; _toast.layer.cornerRadius = 10; _toast.alpha = 0; _toast.autoresizingMask = UIViewAutoresizingFlexibleLeftMargin | UIViewAutoresizingFlexibleRightMargin;
    [self.view addSubview:_toast];
    _nav.alpha = 0; _tool.alpha = 0; _bars = NO;
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(memWarn) name:UIApplicationDidReceiveMemoryWarningNotification object:nil];
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(saveProgress) name:UIApplicationDidEnterBackgroundNotification object:nil];

    dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_DEFAULT, 0), ^{
        BOOL ok = [_book open];
        dispatch_async(dispatch_get_main_queue(), ^{ [self opened:ok]; });
    });
}

- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }

- (void)viewWillAppear:(BOOL)animated {
    [super viewWillAppear:animated];
    [[UIApplication sharedApplication] setStatusBarHidden:YES withAnimation:UIStatusBarAnimationFade];
    [UIApplication sharedApplication].idleTimerDisabled = YES;
    _origBright = [UIScreen mainScreen].brightness;
    [self applyBrightness];
}
- (void)viewWillDisappear:(BOOL)animated {
    [super viewWillDisappear:animated];
    [self saveProgress];
    [[UIApplication sharedApplication] setStatusBarHidden:NO withAnimation:UIStatusBarAnimationFade];
    [UIApplication sharedApplication].idleTimerDisabled = NO;
    [UIScreen mainScreen].brightness = _origBright;
}

- (void)applyBrightness { float b = MCStore.shared.brightness; if (b >= 0) [UIScreen mainScreen].brightness = b; else [UIScreen mainScreen].brightness = _origBright; }
- (void)applyWarm { _warm.alpha = MCStore.shared.warm * 0.35f; _warm.hidden = MCStore.shared.warm < 0.01f; }

- (void)opened:(BOOL)ok {
    if (!ok) {
        [_spin stopAnimating];
        UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Не открывается" message:_book.error ?: @"Книга не открылась" delegate:self cancelButtonTitle:@"Закрыть" otherButtonTitles:nil];
        a.tag = 9; [a show]; return;
    }
    _n = [_book pageCount]; _ready = YES;
    _cur = MAX(0, MIN(_n - 1, [MCStore.shared pageOfBook:_book]));
    if ([MCStore.shared progressOfBook:_book] >= 0.999f) _cur = 0;   // дочитанную открываем с начала
    [self normalizeCur];
    _slider.maximumValue = MAX(1, _n - 1); _slider.enabled = _n > 1;
    _slider.transform = MCStore.shared.mangaRTL ? CGAffineTransformMakeScale(-1, 1) : CGAffineTransformIdentity;
    [self showCurrentDirection:0];
}
- (void)alertView:(UIAlertView *)a clickedButtonAtIndex:(NSInteger)i { [self closeReader]; }

#pragma mark - наборы страниц (разворот)

- (BOOL)spreadActive { return UIInterfaceOrientationIsLandscape(self.interfaceOrientation) && MCStore.shared.spreadLandscape && _n > 2; }
- (BOOL)isWide:(NSInteger)i { CGSize s = [_book sizeOfPage:i]; return s.width > s.height * 1.1f; }
- (NSArray *)setAt:(NSInteger)i {
    NSNumber *a = [NSNumber numberWithInteger:i];
    if ([self spreadActive] && i >= 1 && (i % 2) == 1 && i + 1 < _n && ![self isWide:i] && ![self isWide:i + 1]) return [NSArray arrayWithObjects:a, [NSNumber numberWithInteger:i + 1], nil];
    return [NSArray arrayWithObject:a];
}
- (NSInteger)nextFrom:(NSInteger)i { return i + (NSInteger)[[self setAt:i] count]; }
- (NSInteger)prevFrom:(NSInteger)i {
    NSInteger e = i - 1; if (e <= 0) return 0;
    if ([self spreadActive] && (e % 2) == 0 && e - 1 >= 1 && ![self isWide:e - 1] && ![self isWide:e]) return e - 1;
    return e;
}
- (void)normalizeCur {
    if ([self spreadActive] && _cur > 0 && (_cur % 2) == 0) { NSArray *s = [self setAt:_cur - 1]; if ([s count] == 2) _cur = _cur - 1; }
}

#pragma mark - показ страницы

- (CGFloat)pagePx { CGFloat p = [MCStore.shared readerMaxPixel]; return p; }

- (UIImage *)pageImage:(NSInteger)i px:(CGFloat)px {
    NSNumber *k = [NSNumber numberWithInteger:i];
    UIImage *im;
    @synchronized (_cache) { im = [_cache objectForKey:k]; }
    if (im && MAX(im.size.width, im.size.height) >= px * 0.9f) return im;
    im = [_book imageForPage:i maxPixel:px];
    if (im) @synchronized (_cache) { [_cache setObject:im forKey:k]; }
    return im;
}

- (UIImage *)composeSet:(NSArray *)set {
    BOOL two = [set count] == 2;
    CGFloat px = [self pagePx] * (two ? 0.8f : 1.0f);
    UIImage *a = [self pageImage:[[set objectAtIndex:0] integerValue] px:px];
    if (!two || !a) return a;
    UIImage *b = [self pageImage:[[set objectAtIndex:1] integerValue] px:px];
    if (!b) return a;
    BOOL rtl = MCStore.shared.mangaRTL;
    UIImage *left = rtl ? b : a, *right = rtl ? a : b;
    CGFloat H = MAX(left.size.height, right.size.height);
    CGFloat lw = left.size.width * H / left.size.height, rw = right.size.width * H / right.size.height;
    UIGraphicsBeginImageContextWithOptions(CGSizeMake(lw + rw, H), YES, 1.0f);
    [[UIColor blackColor] set]; UIRectFill(CGRectMake(0, 0, lw + rw, H));
    [left drawInRect:CGRectMake(0, 0, lw, H)]; [right drawInRect:CGRectMake(lw, 0, rw, H)];
    UIImage *out = UIGraphicsGetImageFromCurrentImageContext();
    UIGraphicsEndImageContext();
    return out;
}

- (void)showCurrentDirection:(int)dir {
    if (!_ready) return;
    _shown = [self setAt:_cur];
    int tok = ++_token;
    NSArray *set = _shown;
    [self updatePill];
    BOOL hasImage = _img.image != nil;
    if (!hasImage) [_spin startAnimating]; else [self performSelector:@selector(delayedSpin:) withObject:[NSNumber numberWithInt:tok] afterDelay:0.35];
    dispatch_async(_q, ^{
        @autoreleasepool {
            UIImage *im = (tok == _token) ? [self composeSet:set] : nil;
            dispatch_async(dispatch_get_main_queue(), ^{
                if (tok != _token) return;
                [_spin stopAnimating];
                if (!im) { [self toast:@"Страница не читается"]; return; }
                [self displayImage:im direction:dir];
                [self prefetchFrom:tok];
            });
        }
    });
    [self saveProgress];
}
- (void)delayedSpin:(NSNumber *)tok { if ([tok intValue] == _token) [_spin startAnimating]; }

- (void)displayImage:(UIImage *)im direction:(int)dir {
    void (^apply)(void) = ^{ _img.image = im; _imgSize = im.size; [self fitImage]; };
    NSInteger anim = MCStore.shared.pageAnim;
    if (dir == 0 || anim == 0 || !_img.image) { apply(); return; }
    if (anim == 1) [UIView transitionWithView:_stage duration:0.25 options:UIViewAnimationOptionTransitionCrossDissolve animations:apply completion:nil];
    else {
        BOOL forwardVisual = (dir > 0);
        [UIView transitionWithView:_stage duration:0.45 options:forwardVisual ? UIViewAnimationOptionTransitionCurlUp : UIViewAnimationOptionTransitionCurlDown animations:apply completion:nil];
    }
}

- (void)fitImage {
    if (_imgSize.width < 1) return;
    _scroll.zoomScale = 1;
    CGSize bs = _scroll.bounds.size;
    CGFloat sc = MCStore.shared.fitWidth ? bs.width / _imgSize.width : MIN(bs.width / _imgSize.width, bs.height / _imgSize.height);
    CGSize fs = CGSizeMake(floorf(_imgSize.width * sc), floorf(_imgSize.height * sc));
    _img.frame = CGRectMake(0, 0, fs.width, fs.height);
    _scroll.contentSize = fs; _scroll.contentOffset = CGPointZero;
    [self centerContent];
}
- (void)centerContent {
    CGSize bs = _scroll.bounds.size; CGRect f = _img.frame;
    f.origin.x = f.size.width < bs.width ? floorf((bs.width - f.size.width) / 2) : 0;
    f.origin.y = f.size.height < bs.height ? floorf((bs.height - f.size.height) / 2) : 0;
    _img.frame = f;
}
- (UIView *)viewForZoomingInScrollView:(UIScrollView *)s { return _img; }
- (void)scrollViewDidZoom:(UIScrollView *)s { [self centerContent]; }
- (void)viewDidLayoutSubviews {
    [super viewDidLayoutSubviews];
    CGSize bs = _scroll.bounds.size;
    if (_img.image && !CGSizeEqualToSize(bs, _fitBounds)) { _fitBounds = bs; [self fitImage]; }
    [self layoutPill];
}

- (void)didRotateFromInterfaceOrientation:(UIInterfaceOrientation)from {
    if (!_ready) return;
    NSArray *before = _shown;
    [self normalizeCur];
    if (![[self setAt:_cur] isEqualToArray:before]) [self showCurrentDirection:0]; else { [self fitImage]; [self updatePill]; }
}

#pragma mark - предзагрузка и память

- (void)prefetchFrom:(int)tok {
    NSInteger ahead = MCStore.shared.cachePages, spread = [_shown count];
    NSInteger from = _cur + spread, to = MIN(_n - 1, from + ahead - 1 + ([self spreadActive] ? 1 : 0));
    NSInteger lo = MAX(0, _cur - 2);
    NSMutableArray *want = [NSMutableArray array];
    for (NSInteger i = from; i <= to; i++) [want addObject:[NSNumber numberWithInteger:i]];
    if (_cur > 0) [want addObject:[NSNumber numberWithInteger:_cur - 1]];
    NSInteger hi = to;
    @synchronized (_cache) {
        for (NSNumber *k in [_cache allKeys]) { NSInteger p = [k integerValue]; BOOL shown = [_shown containsObject:k]; if (!shown && (p < lo || p > hi)) [_cache removeObjectForKey:k]; }
    }
    CGFloat px = [self pagePx] * ([self spreadActive] ? 0.8f : 1.0f);
    for (NSNumber *k in want) {
        dispatch_async(_pq, ^{
            @autoreleasepool {
                if (tok != _token) return;
                BOOL have; @synchronized (_cache) { have = [_cache objectForKey:k] != nil; }
                if (!have) [self pageImage:[k integerValue] px:px];
            }
        });
    }
}
- (void)memWarn {
    @synchronized (_cache) { for (NSNumber *k in [_cache allKeys]) if (![_shown containsObject:k]) [_cache removeObjectForKey:k]; }
}

#pragma mark - навигация

- (void)goPage:(NSInteger)p direction:(int)dir {
    p = MAX(0, MIN(_n - 1, p));
    if (p == _cur && [_shown count]) return;
    _cur = p; [self normalizeCur];
    [self showCurrentDirection:dir];
}
- (void)nextPage {
    if (!_ready) return;
    NSInteger nx = [self nextFrom:_cur];
    if (nx >= _n) { [self toast:@"Конец книги"]; return; }
    _cur = nx; [self showCurrentDirection:1];
}
- (void)prevPage {
    if (!_ready) return;
    if (_cur <= 0) { [self toast:@"Это первая страница"]; return; }
    _cur = [self prevFrom:_cur]; [self showCurrentDirection:-1];
}

- (void)swiped:(UISwipeGestureRecognizer *)g {
    if (_scroll.zoomScale > 1.02f) return;
    BOOL rtl = MCStore.shared.mangaRTL;
    BOOL toRight = (g.direction == UISwipeGestureRecognizerDirectionRight);
    if (toRight == rtl) [self nextPage]; else [self prevPage];       // палец вправо: в обычной книге назад, в манге вперёд
}

- (BOOL)gestureRecognizer:(UIGestureRecognizer *)g shouldRecognizeSimultaneouslyWithGestureRecognizer:(UIGestureRecognizer *)o { return YES; }
- (BOOL)gestureRecognizer:(UIGestureRecognizer *)g shouldReceiveTouch:(UITouch *)t {
    UIView *v = t.view;
    while (v && v != _stage) { if ([v isKindOfClass:[UIControl class]]) return NO; v = v.superview; }
    return YES;
}

- (void)tapped:(UITapGestureRecognizer *)g {
    CGPoint p = [g locationInView:_stage];
    CGFloat w = _stage.bounds.size.width, f = p.x / w;
    BOOL rtl = MCStore.shared.mangaRTL;
    if (MCStore.shared.edgeTap && (f < 0.26f || f > 0.74f)) {
        [NSObject cancelPreviousPerformRequestsWithTarget:self selector:@selector(toggleBars) object:nil];
        BOOL left = f < 0.5f;
        if (left == rtl) [self prevPage]; else [self nextPage];
        return;
    }
    NSTimeInterval now = [NSDate timeIntervalSinceReferenceDate];
    if (now - _lastTapT < 0.32 && fabs(p.x - _lastTapP.x) < 40 && fabs(p.y - _lastTapP.y) < 40) {   // двойное касание — приблизить/вернуть
        [NSObject cancelPreviousPerformRequestsWithTarget:self selector:@selector(toggleBars) object:nil];
        _lastTapT = 0;
        if (_scroll.zoomScale > 1.05f) [_scroll setZoomScale:1 animated:YES];
        else {
            CGPoint ip = [g locationInView:_img]; CGFloat z = 2.2f, ww = _scroll.bounds.size.width / z, hh = _scroll.bounds.size.height / z;
            [_scroll zoomToRect:CGRectMake(ip.x - ww / 2, ip.y - hh / 2, ww, hh) animated:YES];
        }
        return;
    }
    _lastTapT = now; _lastTapP = p;
    [self performSelector:@selector(toggleBars) withObject:nil afterDelay:0.33];
}

#pragma mark - панели

- (void)toggleBars { [self setBars:!_bars]; }
- (void)setBars:(BOOL)on {
    _bars = on; [self updatePill];
    [UIView animateWithDuration:0.2 animations:^{ _nav.alpha = on ? 1 : 0; _tool.alpha = on ? 1 : 0; }];
    if (!on && _pop) { [_pop dismissPopoverAnimated:YES]; _pop = nil; }
}
- (void)layoutPill {
    CGFloat w = MAX(160, [_pill.text sizeWithFont:_pill.font].width + 32);
    CGRect b = self.view.bounds;
    _pill.frame = CGRectMake((b.size.width - w) / 2, b.size.height - 44 - 40 - (_bars ? 0 : -44), w, 26);
    _toast.frame = CGRectMake((b.size.width - MAX(180, [_toast.text sizeWithFont:_toast.font].width + 40)) / 2, 70, MAX(180, [_toast.text sizeWithFont:_toast.font].width + 40), 36);
}
- (void)updatePill {
    if (!_ready) return;
    NSInteger a = [[_shown objectAtIndex:0] integerValue] + 1, c = [[_shown lastObject] integerValue] + 1;
    NSMutableString *s = [NSMutableString stringWithString:(a == c) ? [NSString stringWithFormat:@"%ld из %ld", (long)a, (long)_n] : [NSString stringWithFormat:@"%ld–%ld из %ld", (long)a, (long)c, (long)_n]];
    if ([_shown count] == 2) [s appendString:@" · разворот"];
    if (MCStore.shared.mangaRTL) [s appendString:@" · манга ←"];
    _pill.text = s;
    BOOL bm = [[MCStore.shared bookmarksOfBook:_book] containsObject:[NSNumber numberWithInteger:_cur]];
    _bmBtn.title = bm ? @"★ Закладка" : @"Закладка";
    _slider.value = (float)_cur;
    [self layoutPill];
    [NSObject cancelPreviousPerformRequestsWithTarget:self selector:@selector(hidePill) object:nil];
    [UIView animateWithDuration:0.15 animations:^{ _pill.alpha = 1; }];
    if (!_bars) [self performSelector:@selector(hidePill) withObject:nil afterDelay:1.3];
}
- (void)hidePill { if (!_bars) [UIView animateWithDuration:0.3 animations:^{ _pill.alpha = 0; }]; }

- (void)toast:(NSString *)t {
    _toast.text = t; [self layoutPill]; _toast.alpha = 1;
    [NSObject cancelPreviousPerformRequestsWithTarget:self selector:@selector(hideToast) object:nil];
    [self performSelector:@selector(hideToast) withObject:nil afterDelay:1.4];
}
- (void)hideToast { [UIView animateWithDuration:0.3 animations:^{ _toast.alpha = 0; }]; }

- (void)sliderMoved {
    NSInteger p = (NSInteger)(_slider.value + 0.5f);
    _pill.text = [NSString stringWithFormat:@"%ld из %ld", (long)p + 1, (long)_n]; _pill.alpha = 1; [self layoutPill];
}
- (void)sliderDone { [self goPage:(NSInteger)(_slider.value + 0.5f) direction:0]; if (!_bars) return; }

- (void)toggleBookmark {
    BOOL added = [MCStore.shared toggleBookmark:_cur forBook:_book];
    [self toast:added ? [NSString stringWithFormat:@"Закладка на странице %ld", (long)_cur + 1] : @"Закладка снята"];
    [self updatePill];
}

#pragma mark - всплывающие окна

- (void)dismissPop { if (_pop) { [_pop dismissPopoverAnimated:NO]; _pop = nil; } }
- (void)popoverControllerDidDismissPopover:(UIPopoverController *)p { _pop = nil; }

- (void)showPages:(UIBarButtonItem *)b {
    if (_pop) { [self dismissPop]; return; }
    MCThumbsController *t = [[MCThumbsController alloc] initWithBook:_book current:_cur];
    __unsafe_unretained MCReaderController *me = self;
    t.onSelect = ^(NSInteger p) { [me dismissPop]; [me goPage:p direction:0]; };
    _pop = [[UIPopoverController alloc] initWithContentViewController:t]; _pop.delegate = self;
    [_pop presentPopoverFromBarButtonItem:b permittedArrowDirections:UIPopoverArrowDirectionDown animated:YES];
}
- (void)showBright:(UIBarButtonItem *)b {
    if (_pop) { [self dismissPop]; return; }
    MCBrightController *c = [[MCBrightController alloc] init];
    __unsafe_unretained MCReaderController *me = self;
    c.onChange = ^{ [me applyBrightness]; [me applyWarm]; };
    _pop = [[UIPopoverController alloc] initWithContentViewController:c]; _pop.delegate = self;
    [_pop presentPopoverFromBarButtonItem:b permittedArrowDirections:UIPopoverArrowDirectionDown animated:YES];
}
- (void)showView:(UIBarButtonItem *)b {
    if (_pop) { [self dismissPop]; return; }
    MCStore *s = MCStore.shared;
    UIActionSheet *sh = [[UIActionSheet alloc] initWithTitle:nil delegate:self cancelButtonTitle:nil destructiveButtonTitle:nil otherButtonTitles:
        s.fitWidth ? @"Вписать страницу целиком" : @"По ширине страницы",
        s.spreadLandscape ? @"Выключить разворот в альбомной" : @"Включить разворот в альбомной",
        s.mangaRTL ? @"Читать слева направо" : @"Манга: читать справа налево", nil];
    sh.tag = 5; [sh showFromBarButtonItem:b animated:YES];
}
- (void)actionSheet:(UIActionSheet *)sh clickedButtonAtIndex:(NSInteger)i {
    MCStore *s = MCStore.shared;
    if (i == 0) { s.fitWidth = !s.fitWidth; [self fitImage]; }
    else if (i == 1) { s.spreadLandscape = !s.spreadLandscape; [self normalizeCur]; [self showCurrentDirection:0]; }
    else if (i == 2) { s.mangaRTL = !s.mangaRTL; _slider.transform = s.mangaRTL ? CGAffineTransformMakeScale(-1, 1) : CGAffineTransformIdentity; [self showCurrentDirection:0]; }
}

#pragma mark - выход

- (void)saveProgress { if (_ready && _n > 0) [MCStore.shared setPage:_cur count:_n forBook:_book]; [MCStore.shared saveNow]; }

- (void)closeReader {
    if (_closing) return; _closing = YES;
    [NSObject cancelPreviousPerformRequestsWithTarget:self];
    _token++; [self dismissPop]; [self saveProgress];
    [self dismissModalViewControllerAnimated:YES];
    dispatch_async(_pq, ^{ dispatch_async(_q, ^{ [_book close]; }); });
}

@end
