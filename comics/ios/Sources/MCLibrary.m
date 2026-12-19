#import "MCLibrary.h"
#import "MCStore.h"
#import "MCStation.h"
#import "MCReader.h"
#import <QuartzCore/QuartzCore.h>

static NSString *SizeText(unsigned long long b) {
    if (b >= 1048576ULL) return [NSString stringWithFormat:@"%.1f МБ", b / 1048576.0];
    return [NSString stringWithFormat:@"%llu КБ", MAX(1ULL, b / 1024)];
}

static NSString *ProgressText(MCBook *b) {
    MCStore *s = MCStore.shared;
    float p = [s progressOfBook:b];
    if ([s lastReadOfBook:b] == 0) return @"Не открывалась";
    if (p >= 0.999f) return @"Прочитано";
    return [NSString stringWithFormat:@"Прочитано %d%%", (int)(p * 100 + 0.5f)];
}

#pragma mark - обложка (плитка)

@implementation MCCoverView {
    UIImageView *_img;
    UILabel *_title, *_letter, *_done;
    UIView *_track, *_fill;
    UIButton *_del;
    UILabel *_fav;
    CGFloat _w, _h;
}
@synthesize book = _book;

- (id)initWithFrame:(CGRect)f {
    if ((self = [super initWithFrame:f])) {
        _letter = [[UILabel alloc] init]; _letter.backgroundColor = [UIColor colorWithWhite:0.86f alpha:1]; _letter.textColor = [UIColor colorWithWhite:0.55f alpha:1];
        _letter.textAlignment = UITextAlignmentCenter; _letter.userInteractionEnabled = NO; [self addSubview:_letter];
        _img = [[UIImageView alloc] init]; _img.userInteractionEnabled = NO; _img.backgroundColor = [UIColor whiteColor];
        _img.layer.shadowColor = [UIColor blackColor].CGColor; _img.layer.shadowOpacity = 0.45f; _img.layer.shadowRadius = 4; _img.layer.shadowOffset = CGSizeMake(0, 2);
        [self addSubview:_img];
        _title = [[UILabel alloc] init]; _title.numberOfLines = 2; _title.backgroundColor = [UIColor clearColor]; _title.textAlignment = UITextAlignmentCenter;
        _title.lineBreakMode = UILineBreakModeTailTruncation; _title.userInteractionEnabled = NO; [self addSubview:_title];
        _track = [[UIView alloc] init]; _track.backgroundColor = [UIColor colorWithWhite:0.8f alpha:1]; _track.userInteractionEnabled = NO; [self addSubview:_track];
        _fill = [[UIView alloc] init]; _fill.backgroundColor = [UIColor colorWithRed:0.22f green:0.45f blue:0.85f alpha:1]; [_track addSubview:_fill];
        _fav = [[UILabel alloc] init]; _fav.text = @"★"; _fav.textColor = [UIColor colorWithRed:0.98f green:0.75f blue:0.1f alpha:1]; _fav.backgroundColor = [UIColor clearColor];
        _fav.shadowColor = [UIColor blackColor]; _fav.shadowOffset = CGSizeMake(0, 1); _fav.userInteractionEnabled = NO; [self addSubview:_fav];
        _done = [[UILabel alloc] init]; _done.text = @"✓"; _done.textColor = [UIColor whiteColor]; _done.backgroundColor = [UIColor colorWithRed:0.2f green:0.6f blue:0.25f alpha:1];
        _done.textAlignment = UITextAlignmentCenter; _done.userInteractionEnabled = NO; _done.layer.cornerRadius = 10; [self addSubview:_done];
        _del = [UIButton buttonWithType:UIButtonTypeCustom]; _del.backgroundColor = [UIColor colorWithRed:0.8f green:0.1f blue:0.1f alpha:1];
        [_del setTitle:@"✕" forState:UIControlStateNormal]; _del.layer.cornerRadius = 13; _del.layer.borderColor = [UIColor whiteColor].CGColor; _del.layer.borderWidth = 2;
        _del.titleLabel.font = [UIFont boldSystemFontOfSize:13]; [self addSubview:_del];
    }
    return self;
}

- (void)configureWithBook:(MCBook *)b width:(CGFloat)w height:(CGFloat)h editing:(BOOL)editing large:(BOOL)large {
    self.book = b; _w = w; _h = h;
    MCStore *s = MCStore.shared;
    self.frame = CGRectMake(self.frame.origin.x, self.frame.origin.y, w, h + (large ? 48 : 42));
    _title.font = [UIFont systemFontOfSize:large ? 15 : 12]; _title.text = b.title; _title.textColor = [UIColor blackColor];
    _title.frame = CGRectMake(0, h + 10, w, large ? 38 : 32);
    _letter.frame = CGRectMake(0, 0, w, h); _letter.font = [UIFont boldSystemFontOfSize:large ? 80 : 56];
    NSString *t = [b.title length] ? [[b.title substringToIndex:1] uppercaseString] : @"?";
    _letter.text = t;
    float p = [s progressOfBook:b];
    _track.frame = CGRectMake(0, h + 4, w, 3); _fill.frame = CGRectMake(0, 0, w * (p >= 0.999f ? 1 : p), 3);
    _track.hidden = (p <= 0.001f);
    _done.hidden = (p < 0.999f); _done.frame = CGRectMake(w - 24, 6, 20, 20);
    _fav.hidden = ![s isFavorite:b]; _fav.font = [UIFont systemFontOfSize:large ? 26 : 20]; _fav.frame = CGRectMake(6, 2, 30, 30);
    _del.hidden = !editing; _del.frame = CGRectMake(-6, -6, 26, 26);
    [_del removeTarget:nil action:NULL forControlEvents:UIControlEventTouchUpInside];
    [_del addTarget:self action:@selector(delTapped) forControlEvents:UIControlEventTouchUpInside];
    UIImage *c = [s coverForBook:b];
    if (c) [self setCover:c]; else {
        _img.image = nil; _img.frame = CGRectZero; _letter.hidden = NO;
        [s requestCoverForBook:b completion:^(UIImage *im) { if (im && self.book == b) [self setCover:im]; }];
    }
}

- (void)delTapped { [self sendActionsForControlEvents:UIControlEventApplicationReserved]; }

- (void)setCover:(UIImage *)im {
    if (!im || im.size.width < 1) return;
    CGFloat sc = MIN(_w / im.size.width, _h / im.size.height);
    CGFloat iw = floorf(im.size.width * sc), ih = floorf(im.size.height * sc);
    _img.image = im; _img.frame = CGRectMake(floorf((_w - iw) / 2), _h - ih, iw, ih);
    _img.layer.shadowPath = [UIBezierPath bezierPathWithRect:_img.bounds].CGPath;
    _letter.hidden = YES;
}

- (void)prepareForReuse { self.book = nil; }
@end

#pragma mark - ячейка списка

@interface MCListCell : UITableViewCell
@property (nonatomic, strong) MCBook *book;
- (void)configureWithBook:(MCBook *)b;
@end

@implementation MCListCell {
    UIImageView *_thumb;
    UILabel *_name, *_sub, *_prog;
    UIImageView *_star;
}
@synthesize book = _book;
- (id)initWithStyle:(UITableViewCellStyle)st reuseIdentifier:(NSString *)rid {
    if ((self = [super initWithStyle:UITableViewCellStyleDefault reuseIdentifier:rid])) {
        _thumb = [[UIImageView alloc] initWithFrame:CGRectMake(14, 8, 46, 62)]; _thumb.contentMode = UIViewContentModeScaleAspectFit; _thumb.backgroundColor = [UIColor colorWithWhite:0.9f alpha:1];
        [self.contentView addSubview:_thumb];
        _name = [[UILabel alloc] init]; _name.font = [UIFont boldSystemFontOfSize:17]; _name.backgroundColor = [UIColor clearColor]; [self.contentView addSubview:_name];
        _sub = [[UILabel alloc] init]; _sub.font = [UIFont systemFontOfSize:13]; _sub.textColor = [UIColor grayColor]; _sub.backgroundColor = [UIColor clearColor]; [self.contentView addSubview:_sub];
        _prog = [[UILabel alloc] init]; _prog.font = [UIFont systemFontOfSize:13]; _prog.textColor = [UIColor colorWithRed:0.22f green:0.33f blue:0.53f alpha:1]; _prog.backgroundColor = [UIColor clearColor]; [self.contentView addSubview:_prog];
        self.accessoryType = UITableViewCellAccessoryDisclosureIndicator;
    }
    return self;
}
- (void)layoutSubviews {
    [super layoutSubviews];
    CGFloat x = 74, w = self.contentView.bounds.size.width - x - 8;
    _name.frame = CGRectMake(x, 8, w, 22); _sub.frame = CGRectMake(x, 32, w, 18); _prog.frame = CGRectMake(x, 51, w, 18);
}
- (void)configureWithBook:(MCBook *)b {
    self.book = b; MCStore *s = MCStore.shared;
    _name.text = ([s isFavorite:b] ? @"★ " : @""); _name.text = [_name.text stringByAppendingString:b.title];
    NSInteger n = [s pageCountOfBook:b];
    NSMutableArray *parts = [NSMutableArray array];
    if ([b.series length]) [parts addObject:b.series];
    [parts addObject:b.kind == MCBookPDF ? @"PDF" : (b.kind == MCBookDir ? @"папка" : @"CBZ")];
    if (n > 0) [parts addObject:[NSString stringWithFormat:@"%ld стр.", (long)n]];
    [parts addObject:SizeText(b.size)];
    _sub.text = [parts componentsJoinedByString:@" · "];
    _prog.text = ProgressText(b);
    UIImage *c = [s coverForBook:b];
    if (c) _thumb.image = c; else {
        _thumb.image = nil;
        [s requestCoverForBook:b completion:^(UIImage *im) { if (im && self.book == b) _thumb.image = im; }];
    }
}
- (void)prepareForReuse { [super prepareForReuse]; self.book = nil; _thumb.image = nil; }
@end

#pragma mark - ячейка плиток

@interface MCGridCell : UITableViewCell
@property (nonatomic, strong) NSMutableArray *covers;
@property (nonatomic, assign) CGFloat gap;
@end
@implementation MCGridCell
@synthesize covers = _covers, gap = _gap;
- (id)initWithStyle:(UITableViewCellStyle)st reuseIdentifier:(NSString *)rid {
    if ((self = [super initWithStyle:UITableViewCellStyleDefault reuseIdentifier:rid])) {
        _covers = [NSMutableArray array]; self.selectionStyle = UITableViewCellSelectionStyleNone; self.backgroundColor = [UIColor whiteColor];
    }
    return self;
}
- (void)layoutSubviews {
    [super layoutSubviews];
    NSUInteger n = [_covers count]; if (!n) return;
    CGFloat w = self.contentView.bounds.size.width, cw = ((MCCoverView *)[_covers objectAtIndex:0]).bounds.size.width;
    CGFloat total = n * cw + (n - 1) * _gap, x = floorf((w - total) / 2);
    for (MCCoverView *c in _covers) { CGRect f = c.frame; f.origin = CGPointMake(x, 14); c.frame = f; x += cw + _gap; }
}
@end

#pragma mark - экран библиотеки

@implementation MCLibraryController {
    int _mode;
    UITableView *_table;
    UISearchBar *_search;
    UISegmentedControl *_viewSeg, *_filterSeg;
    UILabel *_empty;
    NSArray *_all;
    NSMutableArray *_sections;     // [{t:title, b:NSArray}]
    BOOL _editing, _scanning, _dirty;
    MCBook *_actionBook;
    UIBarButtonItem *_stationBtn, *_editBtn;
}

- (id)initWithMode:(int)mode {
    if ((self = [super init])) {
        _mode = mode; _all = [NSArray array]; _sections = [NSMutableArray array];
        NSArray *t = [NSArray arrayWithObjects:@"Библиотека", @"Продолжить", @"Избранное", nil];
        self.title = [t objectAtIndex:mode];
    }
    return self;
}
- (void)dealloc { [[NSNotificationCenter defaultCenter] removeObserver:self]; }

- (void)loadView {
    UIView *root = [[UIView alloc] initWithFrame:CGRectMake(0, 0, 768, 960)];
    root.backgroundColor = [UIColor whiteColor]; root.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
    self.view = root;
}

- (void)viewDidLoad {
    [super viewDidLoad];
    UIView *bar = [[UIView alloc] initWithFrame:CGRectMake(0, 0, self.view.bounds.size.width, 44)];
    bar.autoresizingMask = UIViewAutoresizingFlexibleWidth; bar.backgroundColor = [UIColor colorWithRed:0.78f green:0.8f blue:0.83f alpha:1];
    _search = [[UISearchBar alloc] initWithFrame:CGRectMake(0, 0, bar.bounds.size.width - 250, 44)];
    _search.autoresizingMask = UIViewAutoresizingFlexibleWidth; _search.delegate = self; _search.placeholder = @"Поиск";
    _search.autocapitalizationType = UITextAutocapitalizationTypeNone;
    [bar addSubview:_search];
    _viewSeg = [[UISegmentedControl alloc] initWithItems:[NSArray arrayWithObjects:@"Список", @"Обложки", @"Крупно", nil]];
    _viewSeg.segmentedControlStyle = UISegmentedControlStyleBar; _viewSeg.frame = CGRectMake(bar.bounds.size.width - 240, 8, 230, 30);
    _viewSeg.autoresizingMask = UIViewAutoresizingFlexibleLeftMargin; _viewSeg.selectedSegmentIndex = MCStore.shared.viewMode;
    [_viewSeg addTarget:self action:@selector(viewModeChanged) forControlEvents:UIControlEventValueChanged];
    [bar addSubview:_viewSeg];
    [self.view addSubview:bar];

    _table = [[UITableView alloc] initWithFrame:CGRectMake(0, 44, self.view.bounds.size.width, self.view.bounds.size.height - 44) style:UITableViewStylePlain];
    _table.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
    _table.dataSource = self; _table.delegate = self; _table.backgroundColor = [UIColor whiteColor];
    [self.view addSubview:_table];

    _empty = [[UILabel alloc] init]; _empty.numberOfLines = 0; _empty.textAlignment = UITextAlignmentCenter; _empty.textColor = [UIColor grayColor];
    _empty.backgroundColor = [UIColor clearColor]; _empty.font = [UIFont systemFontOfSize:17]; _empty.hidden = YES;
    _empty.autoresizingMask = UIViewAutoresizingFlexibleLeftMargin | UIViewAutoresizingFlexibleRightMargin | UIViewAutoresizingFlexibleTopMargin | UIViewAutoresizingFlexibleBottomMargin;
    [self.view addSubview:_empty];

    if (_mode == 0) {
        _filterSeg = [[UISegmentedControl alloc] initWithItems:[NSArray arrayWithObjects:@"Все", @"Комиксы", @"PDF", nil]];
        _filterSeg.segmentedControlStyle = UISegmentedControlStyleBar; _filterSeg.selectedSegmentIndex = 0;
        [_filterSeg setWidth:80 forSegmentAtIndex:0]; [_filterSeg setWidth:100 forSegmentAtIndex:1]; [_filterSeg setWidth:80 forSegmentAtIndex:2];
        [_filterSeg addTarget:self action:@selector(rebuild) forControlEvents:UIControlEventValueChanged];
        self.navigationItem.titleView = _filterSeg;
        _stationBtn = [[UIBarButtonItem alloc] initWithTitle:@"Станция" style:UIBarButtonItemStyleBordered target:self action:@selector(openStation)];
        self.navigationItem.rightBarButtonItem = _stationBtn;
    }
    _editBtn = [[UIBarButtonItem alloc] initWithTitle:@"Правка" style:UIBarButtonItemStyleBordered target:self action:@selector(toggleEdit)];
    self.navigationItem.leftBarButtonItem = _editBtn;
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(libChanged) name:MCLibraryChanged object:nil];
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(stationChanged) name:MCStationChanged object:nil];
}

- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }
- (void)willAnimateRotationToInterfaceOrientation:(UIInterfaceOrientation)o duration:(NSTimeInterval)d { [_table reloadData]; }

- (void)viewWillAppear:(BOOL)animated {
    [super viewWillAppear:animated];
    _viewSeg.selectedSegmentIndex = MCStore.shared.viewMode;
    [self reloadBooks];
    [self stationChanged];
}

- (void)libChanged { if (self.isViewLoaded && self.view.window) [self reloadBooks]; else _dirty = YES; }

- (void)stationChanged {
    MCStation *st = MCStation.shared;
    _stationBtn.title = (st.pendingCount > 0 && !st.downloading) ? [NSString stringWithFormat:@"Станция (%ld)", (long)st.pendingCount] : (st.downloading ? @"Загрузка…" : @"Станция");
}

- (void)openStation { [self.navigationController pushViewController:[[MCStationController alloc] init] animated:YES]; }

- (void)reloadBooks {
    if (_scanning) { _dirty = YES; return; }
    _scanning = YES;
    dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_DEFAULT, 0), ^{
        NSArray *books = [MCStore.shared scanBooks];
        dispatch_async(dispatch_get_main_queue(), ^{
            _all = books; _scanning = NO; [self rebuild];
            if (_dirty) { _dirty = NO; [self reloadBooks]; }
        });
    });
}

- (void)rebuild {
    MCStore *s = MCStore.shared;
    NSString *q = [[_search.text lowercaseString] stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceCharacterSet]];
    NSMutableArray *list = [NSMutableArray array];
    for (MCBook *b in _all) {
        if (_mode == 0) {
            NSInteger f = _filterSeg.selectedSegmentIndex;
            if (f == 1 && b.kind == MCBookPDF) continue;
            if (f == 2 && b.kind != MCBookPDF) continue;
        }
        if (_mode == 2 && ![s isFavorite:b]) continue;
        if (_mode == 1 && [s lastReadOfBook:b] == 0) continue;
        if ([q length] && [[[b.title stringByAppendingString:b.series] lowercaseString] rangeOfString:q].location == NSNotFound) continue;
        [list addObject:b];
    }
    [_sections removeAllObjects];
    if (_mode == 1) {
        NSMutableArray *now = [NSMutableArray array], *done = [NSMutableArray array];
        for (MCBook *b in list) { if ([s progressOfBook:b] >= 0.999f) [done addObject:b]; else [now addObject:b]; }
        NSComparator byLast = ^NSComparisonResult(MCBook *x, MCBook *y) { NSTimeInterval a = [s lastReadOfBook:x], c = [s lastReadOfBook:y]; return a > c ? NSOrderedAscending : (a < c ? NSOrderedDescending : NSOrderedSame); };
        [now sortUsingComparator:byLast]; [done sortUsingComparator:byLast];
        if ([now count]) [_sections addObject:[NSDictionary dictionaryWithObjectsAndKeys:@"Читаю сейчас", @"t", now, @"b", nil]];
        if ([done count]) [_sections addObject:[NSDictionary dictionaryWithObjectsAndKeys:@"Прочитано", @"t", done, @"b", nil]];
    } else if (_mode == 0 && ![q length] && _filterSeg.selectedSegmentIndex == 0) {
        NSMutableArray *cont = [NSMutableArray array];
        for (MCBook *b in list) { float p = [s progressOfBook:b]; if ([s lastReadOfBook:b] > 0 && p < 0.999f) [cont addObject:b]; }
        [cont sortUsingComparator:^NSComparisonResult(MCBook *x, MCBook *y) { NSTimeInterval a = [s lastReadOfBook:x], c = [s lastReadOfBook:y]; return a > c ? NSOrderedAscending : (a < c ? NSOrderedDescending : NSOrderedSame); }];
        if ([cont count] > 4) [cont removeObjectsInRange:NSMakeRange(4, [cont count] - 4)];
        if ([cont count]) [_sections addObject:[NSDictionary dictionaryWithObjectsAndKeys:@"Продолжить чтение", @"t", cont, @"b", nil]];
        if ([list count]) [_sections addObject:[NSDictionary dictionaryWithObjectsAndKeys:@"Все книги", @"t", list, @"b", nil]];
    } else if ([list count]) {
        [_sections addObject:[NSDictionary dictionaryWithObjectsAndKeys:@"", @"t", list, @"b", nil]];
    }
    [_table reloadData];
    BOOL none = [_sections count] == 0;
    _empty.hidden = !none;
    if (none) {
        NSString *msg;
        if ([q length]) msg = @"Ничего не найдено";
        else if (_mode == 1) msg = @"Здесь появятся книги, которые вы начали читать";
        else if (_mode == 2) msg = @"В избранное можно добавить книгу долгим нажатием на обложку";
        else msg = @"Книг пока нет.\n\nНажмите «Станция», чтобы скачать комиксы с компьютера, или скопируйте файлы CBZ и PDF в папку приложения через iTunes или SSH.";
        _empty.text = msg;
        CGFloat w = MIN(520, self.view.bounds.size.width - 60);
        _empty.frame = CGRectMake((self.view.bounds.size.width - w) / 2, self.view.bounds.size.height / 2 - 90, w, 180);
    }
}

- (void)searchBar:(UISearchBar *)sb textDidChange:(NSString *)t { [self rebuild]; }
- (void)searchBarSearchButtonClicked:(UISearchBar *)sb { [sb resignFirstResponder]; }

- (void)viewModeChanged { MCStore.shared.viewMode = _viewSeg.selectedSegmentIndex; [_table setEditing:NO]; [_table reloadData]; }

- (void)toggleEdit {
    _editing = !_editing;
    _editBtn.title = _editing ? @"Готово" : @"Правка"; _editBtn.style = _editing ? UIBarButtonItemStyleDone : UIBarButtonItemStyleBordered;
    if (MCStore.shared.viewMode == 0) [_table setEditing:_editing animated:YES]; else [_table reloadData];
}

#pragma mark - таблица

- (void)gridMetrics:(CGFloat *)w height:(CGFloat *)h perRow:(int *)n gap:(CGFloat *)gap {
    BOOL large = MCStore.shared.viewMode == 2;
    *w = large ? 250 : 150; *h = large ? 340 : 205; *gap = large ? 26 : 22;
    *n = MAX(1, (int)((_table.bounds.size.width - 20) / (*w + *gap)));
}

- (NSInteger)numberOfSectionsInTableView:(UITableView *)t { return (NSInteger)[_sections count]; }
- (NSString *)tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s {
    NSString *x = [[_sections objectAtIndex:s] objectForKey:@"t"]; return [x length] ? x : nil;
}
- (NSArray *)booksIn:(NSInteger)s { return [[_sections objectAtIndex:s] objectForKey:@"b"]; }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s {
    NSUInteger c = [[self booksIn:s] count];
    if (MCStore.shared.viewMode == 0) return (NSInteger)c;
    CGFloat w, h, g; int n; [self gridMetrics:&w height:&h perRow:&n gap:&g];
    return (NSInteger)((c + n - 1) / n);
}
- (CGFloat)tableView:(UITableView *)t heightForRowAtIndexPath:(NSIndexPath *)ip {
    if (MCStore.shared.viewMode == 0) return 78;
    CGFloat w, h, g; int n; [self gridMetrics:&w height:&h perRow:&n gap:&g];
    return h + (MCStore.shared.viewMode == 2 ? 48 : 42) + 24;
}

- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    NSArray *books = [self booksIn:ip.section];
    if (MCStore.shared.viewMode == 0) {
        MCListCell *c = (MCListCell *)[t dequeueReusableCellWithIdentifier:@"list"];
        if (!c) c = [[MCListCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:@"list"];
        [c configureWithBook:[books objectAtIndex:ip.row]];
        return c;
    }
    CGFloat w, h, g; int n; [self gridMetrics:&w height:&h perRow:&n gap:&g];
    BOOL large = MCStore.shared.viewMode == 2;
    NSString *rid = large ? @"gridL" : @"gridS";
    MCGridCell *c = (MCGridCell *)[t dequeueReusableCellWithIdentifier:rid];
    if (!c) c = [[MCGridCell alloc] initWithStyle:UITableViewCellStyleDefault reuseIdentifier:rid];
    c.gap = g;
    NSUInteger first = (NSUInteger)ip.row * n, cnt = MIN((NSUInteger)n, [books count] - first);
    while ([c.covers count] > cnt) { [(UIView *)[c.covers lastObject] removeFromSuperview]; [c.covers removeLastObject]; }
    while ([c.covers count] < cnt) {
        MCCoverView *cv = [[MCCoverView alloc] initWithFrame:CGRectMake(0, 0, w, h)];
        [cv addTarget:self action:@selector(coverTapped:) forControlEvents:UIControlEventTouchUpInside];
        [cv addTarget:self action:@selector(coverDelete:) forControlEvents:UIControlEventApplicationReserved];
        UILongPressGestureRecognizer *lp = [[UILongPressGestureRecognizer alloc] initWithTarget:self action:@selector(coverLongPress:)]; lp.minimumPressDuration = 0.5;
        [cv addGestureRecognizer:lp];
        [c.contentView addSubview:cv]; [c.covers addObject:cv];
    }
    for (NSUInteger i = 0; i < cnt; i++) [[c.covers objectAtIndex:i] configureWithBook:[books objectAtIndex:first + i] width:w height:h editing:_editing large:large];
    [c setNeedsLayout];
    return c;
}

- (BOOL)tableView:(UITableView *)t canEditRowAtIndexPath:(NSIndexPath *)ip { return MCStore.shared.viewMode == 0; }
- (void)tableView:(UITableView *)t commitEditingStyle:(UITableViewCellEditingStyle)es forRowAtIndexPath:(NSIndexPath *)ip {
    if (es == UITableViewCellEditingStyleDelete) { _actionBook = [[self booksIn:ip.section] objectAtIndex:ip.row]; [self askDelete]; }
}
- (NSString *)tableView:(UITableView *)t titleForDeleteConfirmationButtonForRowAtIndexPath:(NSIndexPath *)ip { return @"Удалить"; }

- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    [t deselectRowAtIndexPath:ip animated:YES];
    if (MCStore.shared.viewMode == 0) [self openBook:[[self booksIn:ip.section] objectAtIndex:ip.row]];
}

- (void)coverTapped:(MCCoverView *)c { if (c.book && !_editing) [self openBook:c.book]; }
- (void)coverDelete:(MCCoverView *)c { _actionBook = c.book; [self askDelete]; }

- (void)coverLongPress:(UILongPressGestureRecognizer *)g {
    if (g.state != UIGestureRecognizerStateBegan) return;
    MCCoverView *cv = (MCCoverView *)g.view; _actionBook = cv.book; if (!_actionBook) return;
    [self showActionsFromRect:[self.view convertRect:cv.bounds fromView:cv] inView:self.view];
}

- (void)showActionsFromRect:(CGRect)r inView:(UIView *)v {
    BOOL fav = [MCStore.shared isFavorite:_actionBook];
    UIActionSheet *sh = [[UIActionSheet alloc] initWithTitle:_actionBook.title delegate:self cancelButtonTitle:@"Отмена" destructiveButtonTitle:@"Удалить с iPad"
                                           otherButtonTitles:@"Открыть", fav ? @"Убрать из избранного" : @"В избранное", @"Сбросить прогресс", nil];
    sh.tag = 1; [sh showFromRect:r inView:v animated:YES];
}

- (void)actionSheet:(UIActionSheet *)sh clickedButtonAtIndex:(NSInteger)i {
    if (!_actionBook || i == sh.cancelButtonIndex) return;
    MCStore *s = MCStore.shared;
    if (i == sh.destructiveButtonIndex) { [self askDelete]; return; }
    NSInteger k = i - sh.firstOtherButtonIndex;
    if (k == 0) [self openBook:_actionBook];
    else if (k == 1) { [s setFavorite:![s isFavorite:_actionBook] forBook:_actionBook]; [self rebuild]; }
    else if (k == 2) { [s resetProgressOfBook:_actionBook]; [self rebuild]; }
}

- (void)askDelete {
    UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Удалить книгу?" message:[NSString stringWithFormat:@"«%@» будет удалена с iPad. Станция не пришлёт её снова, пока вы сами не попросите.", _actionBook.title]
                                               delegate:self cancelButtonTitle:@"Отмена" otherButtonTitles:@"Удалить", nil];
    a.tag = 2; [a show];
}
- (void)alertView:(UIAlertView *)a clickedButtonAtIndex:(NSInteger)i {
    if (a.tag == 2 && i != a.cancelButtonIndex && _actionBook) { [MCStore.shared deleteBook:_actionBook]; _actionBook = nil; [self reloadBooks]; }
}

- (void)openBook:(MCBook *)b {
    [_search resignFirstResponder];
    MCReaderController *r = [[MCReaderController alloc] initWithBook:b];
    r.modalTransitionStyle = UIModalTransitionStyleCrossDissolve;
    [self presentModalViewController:r animated:YES];
}

@end
