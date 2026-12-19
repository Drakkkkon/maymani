#import "MCStore.h"
#import <CommonCrypto/CommonDigest.h>

NSString *const MCLibraryChanged = @"MCLibraryChanged";

static NSString *const kRTL = @"mc.rtl", *const kSpread = @"mc.spread", *const kEdge = @"mc.edge", *const kAnim = @"mc.anim",
    *const kBright = @"mc.bright", *const kWarm = @"mc.warm", *const kBg = @"mc.bg", *const kCache = @"mc.cache",
    *const kCompress = @"mc.compress", *const kView = @"mc.view", *const kFit = @"mc.fitw", *const kAutoChk = @"mc.autochk",
    *const kAutoDl = @"mc.autodl", *const kAddr = @"mc.addr";

@implementation MCStore {
    NSMutableDictionary *_state;
    NSString *_statePath, *_coverDir;
    NSCache *_covers;
    dispatch_queue_t _coverQ;
    BOOL _dirty;
    NSTimer *_saveTimer;
}
@synthesize docs = _docs, booksDir = _booksDir;

+ (MCStore *)shared {
    static MCStore *s; static dispatch_once_t once;
    dispatch_once(&once, ^{ s = [[MCStore alloc] init]; });
    return s;
}

- (id)init {
    if ((self = [super init])) {
        _docs = [NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES) objectAtIndex:0];
        _booksDir = [_docs stringByAppendingPathComponent:@"Comics"];
        NSFileManager *fm = [NSFileManager defaultManager];
        [fm createDirectoryAtPath:_booksDir withIntermediateDirectories:YES attributes:nil error:nil];
        NSString *lib = [NSSearchPathForDirectoriesInDomains(NSLibraryDirectory, NSUserDomainMask, YES) objectAtIndex:0];
        NSString *sup = [lib stringByAppendingPathComponent:@"MoeComics"];
        [fm createDirectoryAtPath:sup withIntermediateDirectories:YES attributes:nil error:nil];
        _statePath = [sup stringByAppendingPathComponent:@"state.plist"];
        _state = [NSMutableDictionary dictionaryWithContentsOfFile:_statePath];
        if (!_state) _state = [NSMutableDictionary dictionary];
        _coverDir = [[lib stringByAppendingPathComponent:@"Caches"] stringByAppendingPathComponent:@"MoeComicsCovers"];
        [fm createDirectoryAtPath:_coverDir withIntermediateDirectories:YES attributes:nil error:nil];
        _covers = [[NSCache alloc] init]; _covers.countLimit = 80;
        _coverQ = dispatch_queue_create("kz.drakkkkon.comics.covers", DISPATCH_QUEUE_SERIAL);
        [[NSUserDefaults standardUserDefaults] registerDefaults:[NSDictionary dictionaryWithObjectsAndKeys:
            [NSNumber numberWithBool:NO], kRTL, [NSNumber numberWithBool:YES], kSpread, [NSNumber numberWithBool:YES], kEdge,
            [NSNumber numberWithInt:2], kAnim, [NSNumber numberWithFloat:-1], kBright, [NSNumber numberWithFloat:0], kWarm,
            [NSNumber numberWithInt:0], kBg, [NSNumber numberWithInt:3], kCache, [NSNumber numberWithBool:YES], kCompress,
            [NSNumber numberWithInt:1], kView, [NSNumber numberWithBool:NO], kFit, [NSNumber numberWithBool:YES], kAutoChk,
            [NSNumber numberWithBool:NO], kAutoDl, @"", kAddr, nil]];
        [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(saveNow) name:UIApplicationDidEnterBackgroundNotification object:nil];
        [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(saveNow) name:UIApplicationWillTerminateNotification object:nil];
        [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(memWarn) name:UIApplicationDidReceiveMemoryWarningNotification object:nil];
    }
    return self;
}

- (void)memWarn { [_covers removeAllObjects]; }

#pragma mark - настройки

#define DEFS [NSUserDefaults standardUserDefaults]
- (BOOL)mangaRTL { return [DEFS boolForKey:kRTL]; }
- (void)setMangaRTL:(BOOL)v { [DEFS setBool:v forKey:kRTL]; }
- (BOOL)spreadLandscape { return [DEFS boolForKey:kSpread]; }
- (void)setSpreadLandscape:(BOOL)v { [DEFS setBool:v forKey:kSpread]; }
- (BOOL)edgeTap { return [DEFS boolForKey:kEdge]; }
- (void)setEdgeTap:(BOOL)v { [DEFS setBool:v forKey:kEdge]; }
- (NSInteger)pageAnim { return [DEFS integerForKey:kAnim]; }
- (void)setPageAnim:(NSInteger)v { [DEFS setInteger:v forKey:kAnim]; }
- (float)brightness { return [DEFS floatForKey:kBright]; }
- (void)setBrightness:(float)v { [DEFS setFloat:v forKey:kBright]; }
- (float)warm { return [DEFS floatForKey:kWarm]; }
- (void)setWarm:(float)v { [DEFS setFloat:v forKey:kWarm]; }
- (NSInteger)background { return [DEFS integerForKey:kBg]; }
- (void)setBackground:(NSInteger)v { [DEFS setInteger:v forKey:kBg]; }
- (NSInteger)cachePages { return [DEFS integerForKey:kCache]; }
- (void)setCachePages:(NSInteger)v { [DEFS setInteger:v forKey:kCache]; }
- (BOOL)compress { return [DEFS boolForKey:kCompress]; }
- (void)setCompress:(BOOL)v { [DEFS setBool:v forKey:kCompress]; }
- (NSInteger)viewMode { return [DEFS integerForKey:kView]; }
- (void)setViewMode:(NSInteger)v { [DEFS setInteger:v forKey:kView]; }
- (BOOL)fitWidth { return [DEFS boolForKey:kFit]; }
- (void)setFitWidth:(BOOL)v { [DEFS setBool:v forKey:kFit]; }
- (BOOL)autoCheckStation { return [DEFS boolForKey:kAutoChk]; }
- (void)setAutoCheckStation:(BOOL)v { [DEFS setBool:v forKey:kAutoChk]; }
- (BOOL)autoDownload { return [DEFS boolForKey:kAutoDl]; }
- (void)setAutoDownload:(BOOL)v { [DEFS setBool:v forKey:kAutoDl]; }
- (NSString *)stationAddress { return [DEFS stringForKey:kAddr] ?: @""; }
- (void)setStationAddress:(NSString *)v { [DEFS setObject:(v ?: @"") forKey:kAddr]; }

- (CGFloat)readerMaxPixel { return self.compress ? 1280 : 1920; }

#pragma mark - поиск книг

static BOOL IsImg(NSString *n) {
    NSString *e = [[n pathExtension] lowercaseString];
    return [e isEqualToString:@"jpg"] || [e isEqualToString:@"jpeg"] || [e isEqualToString:@"png"] || [e isEqualToString:@"gif"] || [e isEqualToString:@"bmp"] || [e isEqualToString:@"tif"] || [e isEqualToString:@"tiff"];
}

- (void)scanDir:(NSString *)dir into:(NSMutableArray *)out depth:(int)depth isRoot:(BOOL)root {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSArray *names = [fm contentsOfDirectoryAtPath:dir error:nil];
    int imgs = 0, bookFiles = 0;
    NSMutableArray *subdirs = [NSMutableArray array];
    for (NSString *n in names) {
        if ([n hasPrefix:@"."]) continue;
        NSString *full = [dir stringByAppendingPathComponent:n];
        BOOL isDir = NO;
        if (![fm fileExistsAtPath:full isDirectory:&isDir]) continue;
        if (isDir) { if (![n isEqualToString:@"Inbox"]) [subdirs addObject:full]; continue; }
        NSString *e = [[n pathExtension] lowercaseString];
        if ([e isEqualToString:@"cbz"] || [e isEqualToString:@"zip"] || [e isEqualToString:@"pdf"]) {
            bookFiles++;
            MCBook *b = [[MCBook alloc] init];
            b.path = full; b.kind = [e isEqualToString:@"pdf"] ? MCBookPDF : MCBookCBZ;
            b.title = [n stringByDeletingPathExtension];
            NSDictionary *at = [fm attributesOfItemAtPath:full error:nil];
            b.size = [[at objectForKey:NSFileSize] unsignedLongLongValue];
            b.mtime = [[at objectForKey:NSFileModificationDate] timeIntervalSince1970];
            [out addObject:b];
        } else if (IsImg(n)) imgs++;
    }
    if (!root && imgs >= 3 && bookFiles == 0) {   // папка со страницами
        MCBook *b = [[MCBook alloc] init];
        b.path = dir; b.kind = MCBookDir; b.title = [dir lastPathComponent];
        NSDictionary *at = [fm attributesOfItemAtPath:dir error:nil];
        b.mtime = [[at objectForKey:NSFileModificationDate] timeIntervalSince1970];
        unsigned long long sz = 0;
        for (NSString *n in names) if (IsImg(n)) sz += [[[fm attributesOfItemAtPath:[dir stringByAppendingPathComponent:n] error:nil] objectForKey:NSFileSize] unsignedLongLongValue];
        b.size = sz;
        [out addObject:b];
    }
    if (depth < 5) for (NSString *s in subdirs) [self scanDir:s into:out depth:depth + 1 isRoot:NO];
}

- (NSArray *)scanBooks {
    NSMutableArray *out = [NSMutableArray array];
    [self scanDir:_docs into:out depth:0 isRoot:YES];
    NSString *prefix = [_docs stringByAppendingString:@"/"];
    for (MCBook *b in out) {
        b.relPath = [b.path hasPrefix:prefix] ? [b.path substringFromIndex:[prefix length]] : b.path;
        NSString *parent = [b.relPath stringByDeletingLastPathComponent];
        if ([parent hasPrefix:@"Comics/"]) parent = [parent substringFromIndex:7]; else if ([parent isEqualToString:@"Comics"]) parent = @"";
        b.series = parent;
    }
    [out sortUsingComparator:^NSComparisonResult(MCBook *x, MCBook *y) {
        NSComparisonResult r = [x.series compare:y.series options:NSNumericSearch | NSCaseInsensitiveSearch];
        return r != NSOrderedSame ? r : [x.title compare:y.title options:NSNumericSearch | NSCaseInsensitiveSearch];
    }];
    return out;
}

- (void)deleteBook:(MCBook *)b {
    [[NSFileManager defaultManager] removeItemAtPath:b.path error:nil];
    @synchronized (self) { [_state removeObjectForKey:b.relPath]; _dirty = YES; }
    [self removeCoverFilesForBook:b];
    // станция не должна присылать удалённое снова: помечаем в списке синхронизации
    NSMutableDictionary *sync = [NSMutableDictionary dictionaryWithContentsOfFile:[self syncPath]] ?: [NSMutableDictionary dictionary];
    for (NSString *k in [sync allKeys]) {
        NSDictionary *e = [sync objectForKey:k];
        if ([[e objectForKey:@"rel"] isEqualToString:b.relPath]) {
            NSMutableDictionary *m = [e mutableCopy]; [m setObject:[NSNumber numberWithBool:YES] forKey:@"deleted"]; [sync setObject:m forKey:k];
        }
    }
    [sync writeToFile:[self syncPath] atomically:YES];
    [self saveNow];
    [[NSNotificationCenter defaultCenter] postNotificationName:MCLibraryChanged object:nil];
}

- (NSString *)syncPath {
    NSString *lib = [NSSearchPathForDirectoriesInDomains(NSLibraryDirectory, NSUserDomainMask, YES) objectAtIndex:0];
    return [[lib stringByAppendingPathComponent:@"MoeComics"] stringByAppendingPathComponent:@"sync.plist"];
}

#pragma mark - состояние чтения

- (NSMutableDictionary *)entryForBook:(MCBook *)b create:(BOOL)create {
    @synchronized (self) {
        NSMutableDictionary *e = [_state objectForKey:b.relPath];
        if (!e && create) { e = [NSMutableDictionary dictionary]; [_state setObject:e forKey:b.relPath]; }
        return e;
    }
}
- (void)touch {
    _dirty = YES;
    if (!_saveTimer) _saveTimer = [NSTimer scheduledTimerWithTimeInterval:3 target:self selector:@selector(saveNow) userInfo:nil repeats:NO];
}
- (void)saveNow {
    [_saveTimer invalidate]; _saveTimer = nil;
    if (!_dirty) return;
    NSDictionary *copy;
    @synchronized (self) { copy = [_state copy]; _dirty = NO; }
    [copy writeToFile:_statePath atomically:YES];
}
- (NSInteger)pageOfBook:(MCBook *)b { return [[[self entryForBook:b create:NO] objectForKey:@"p"] integerValue]; }
- (NSInteger)pageCountOfBook:(MCBook *)b { return [[[self entryForBook:b create:NO] objectForKey:@"n"] integerValue]; }
- (NSTimeInterval)lastReadOfBook:(MCBook *)b { return [[[self entryForBook:b create:NO] objectForKey:@"t"] doubleValue]; }
- (float)progressOfBook:(MCBook *)b {
    NSDictionary *e = [self entryForBook:b create:NO];
    NSInteger n = [[e objectForKey:@"n"] integerValue], p = [[e objectForKey:@"p"] integerValue];
    if (n <= 1 || !e) return 0;
    if ([[e objectForKey:@"done"] boolValue]) return 1;
    return MIN(1.0f, (float)(p + 1) / (float)n);
}
- (void)setPage:(NSInteger)p count:(NSInteger)n forBook:(MCBook *)b {
    NSMutableDictionary *e = [self entryForBook:b create:YES];
    @synchronized (self) {
        [e setObject:[NSNumber numberWithInteger:p] forKey:@"p"];
        [e setObject:[NSNumber numberWithInteger:n] forKey:@"n"];
        [e setObject:[NSNumber numberWithDouble:[[NSDate date] timeIntervalSince1970]] forKey:@"t"];
        if (n > 0 && p >= n - 1) [e setObject:[NSNumber numberWithBool:YES] forKey:@"done"]; else [e removeObjectForKey:@"done"];
    }
    [self touch];
}
- (void)resetProgressOfBook:(MCBook *)b {
    NSMutableDictionary *e = [self entryForBook:b create:NO];
    if (!e) return;
    @synchronized (self) { [e removeObjectForKey:@"p"]; [e removeObjectForKey:@"t"]; [e removeObjectForKey:@"done"]; }
    [self touch];
}
- (BOOL)isFavorite:(MCBook *)b { return [[[self entryForBook:b create:NO] objectForKey:@"fav"] boolValue]; }
- (void)setFavorite:(BOOL)f forBook:(MCBook *)b {
    NSMutableDictionary *e = [self entryForBook:b create:YES];
    @synchronized (self) { if (f) [e setObject:[NSNumber numberWithBool:YES] forKey:@"fav"]; else [e removeObjectForKey:@"fav"]; }
    [self touch];
}
- (NSArray *)bookmarksOfBook:(MCBook *)b { return [[self entryForBook:b create:NO] objectForKey:@"bm"] ?: [NSArray array]; }
- (BOOL)toggleBookmark:(NSInteger)page forBook:(MCBook *)b {
    NSMutableDictionary *e = [self entryForBook:b create:YES];
    BOOL added;
    @synchronized (self) {
        NSMutableArray *a = [NSMutableArray arrayWithArray:[e objectForKey:@"bm"] ?: [NSArray array]];
        NSNumber *n = [NSNumber numberWithInteger:page];
        if ([a containsObject:n]) { [a removeObject:n]; added = NO; } else { [a addObject:n]; added = YES; }
        [a sortUsingSelector:@selector(compare:)];
        [e setObject:a forKey:@"bm"];
    }
    [self touch];
    return added;
}

#pragma mark - обложки

- (NSString *)coverFileForBook:(MCBook *)b {
    NSString *key = [NSString stringWithFormat:@"%@|%llu|%.0f", b.relPath, b.size, b.mtime];
    const char *c = [key UTF8String]; unsigned char d[CC_MD5_DIGEST_LENGTH];
    CC_MD5(c, (CC_LONG)strlen(c), d);
    NSMutableString *h = [NSMutableString string];
    for (int i = 0; i < CC_MD5_DIGEST_LENGTH; i++) [h appendFormat:@"%02x", d[i]];
    return [[_coverDir stringByAppendingPathComponent:h] stringByAppendingPathExtension:@"jpg"];
}
- (void)removeCoverFilesForBook:(MCBook *)b { NSString *f = [self coverFileForBook:b]; [_covers removeObjectForKey:f]; [[NSFileManager defaultManager] removeItemAtPath:f error:nil]; }

- (UIImage *)coverForBook:(MCBook *)b {
    NSString *f = [self coverFileForBook:b];
    UIImage *im = [_covers objectForKey:f];
    if (im) return im;
    return nil;
}

- (void)requestCoverForBook:(MCBook *)b completion:(void (^)(UIImage *))cb {
    NSString *f = [self coverFileForBook:b];
    UIImage *m = [_covers objectForKey:f];
    if (m) { cb(m); return; }
    dispatch_async(_coverQ, ^{
        @autoreleasepool {
            UIImage *im = [_covers objectForKey:f];
            if (!im) {
                NSData *d = [NSData dataWithContentsOfFile:f];
                if (d) im = [MCBook decodeData:d maxPixel:0];
                if (!im) {
                    MCBook *tmp = [[MCBook alloc] init];
                    tmp.path = b.path; tmp.kind = b.kind; tmp.title = b.title;
                    if ([tmp open]) {
                        im = [tmp imageForPage:0 maxPixel:420];
                        if (im) [UIImageJPEGRepresentation(im, 0.8f) writeToFile:f atomically:YES];
                    }
                    [tmp close];
                }
                if (im) [_covers setObject:im forKey:f];
            }
            dispatch_async(dispatch_get_main_queue(), ^{ cb(im); });
        }
    });
}

- (unsigned long long)coverCacheBytes {
    unsigned long long t = 0;
    for (NSString *n in [[NSFileManager defaultManager] contentsOfDirectoryAtPath:_coverDir error:nil])
        t += [[[[NSFileManager defaultManager] attributesOfItemAtPath:[_coverDir stringByAppendingPathComponent:n] error:nil] objectForKey:NSFileSize] unsignedLongLongValue];
    return t;
}
- (void)clearCoverCache {
    [_covers removeAllObjects];
    NSFileManager *fm = [NSFileManager defaultManager];
    for (NSString *n in [fm contentsOfDirectoryAtPath:_coverDir error:nil]) [fm removeItemAtPath:[_coverDir stringByAppendingPathComponent:n] error:nil];
}

@end
