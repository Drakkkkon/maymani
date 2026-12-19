#import "MRLibrary.h"
#import "MRCatalog.h"

static NSMutableDictionary *gCache = nil;     // ключ консоли → массив игр
static NSMutableArray *gUnknown = nil;        // файлы, которые не удалось отнести к консоли
static NSMutableArray *gFolderInfo = nil;     // строки для экрана диагностики

@implementation MRLibrary

+ (void)invalidate { gCache = nil; gUnknown = nil; gFolderInfo = nil; }

static NSComparisonResult cmpName(id a, id b) {
    return [[a objectForKey:@"name"] compare:[b objectForKey:@"name"] options:NSCaseInsensitiveSearch | NSNumericSearch];
}

// расширения, по которым консоль определяется однозначно
+ (NSDictionary *)uniqueExtMap {
    NSMutableDictionary *cnt = [NSMutableDictionary dictionary], *owner = [NSMutableDictionary dictionary];
    for (NSDictionary *c in [MRCatalog consoles])
        for (NSString *e in [c objectForKey:@"ext"]) {
            if ([e isEqualToString:@"zip"] || [e isEqualToString:@"bin"] || [e isEqualToString:@"iso"] || [e isEqualToString:@"cue"] || [e isEqualToString:@"chd"]) continue;
            [cnt setObject:[NSNumber numberWithInt:[[cnt objectForKey:e] intValue] + 1] forKey:e];
            [owner setObject:[c objectForKey:@"key"] forKey:e];
        }
    NSMutableDictionary *r = [NSMutableDictionary dictionary];
    for (NSString *e in cnt) if ([[cnt objectForKey:e] intValue] == 1) [r setObject:[owner objectForKey:e] forKey:e];
    return r;
}

+ (void)build {
    if (gCache) return;
    gCache = [NSMutableDictionary dictionary];
    gUnknown = [NSMutableArray array];
    gFolderInfo = [NSMutableArray array];
    NSFileManager *fm = [NSFileManager defaultManager];
    NSDictionary *uniq = [self uniqueExtMap];
    NSMutableSet *seen = [NSMutableSet set];
    NSSet *junk = [NSSet setWithObjects:@"srm", @"txt", @"part", @"png", @"jpg", @"state0", @"state1", @"state2", @"state3", @"json", @"dylib", nil];
    for (NSDictionary *c in [MRCatalog consoles]) [gCache setObject:[NSMutableArray array] forKey:[c objectForKey:@"key"]];

    // 1) папки консолей
    for (NSDictionary *c in [MRCatalog consoles]) {
        NSString *key = [c objectForKey:@"key"];
        NSString *dir = [[MRCatalog romsDir] stringByAppendingPathComponent:[c objectForKey:@"folder"]];
        NSMutableSet *ext = [NSMutableSet set];
        for (NSString *e in [c objectForKey:@"ext"]) [ext addObject:e];
        int found = 0, other = 0;
        NSDirectoryEnumerator *en = [fm enumeratorAtPath:dir];
        NSString *f;
        while ((f = [en nextObject])) {
            if ([[f lastPathComponent] hasPrefix:@"."]) continue;
            NSString *full = [dir stringByAppendingPathComponent:f];
            BOOL isDir = NO;
            [fm fileExistsAtPath:full isDirectory:&isDir];
            if (isDir) continue;
            NSString *e = [[f pathExtension] lowercaseString];
            if ([ext containsObject:e]) {
                [seen addObject:full];
                [[gCache objectForKey:key] addObject:[NSDictionary dictionaryWithObjectsAndKeys:full, @"path", [[f lastPathComponent] stringByDeletingPathExtension], @"name", key, @"console", nil]];
                found++;
            } else if (![junk containsObject:e]) {
                other++;
                [gUnknown addObject:[NSString stringWithFormat:@"ROMs/%@/%@", [c objectForKey:@"folder"], f]];
            }
        }
        if (found || other) [gFolderInfo addObject:[NSString stringWithFormat:@"ROMs/%@: игр %d%@", [c objectForKey:@"folder"], found, other ? [NSString stringWithFormat:@", не распознано %d", other] : @""]];
    }

    // 2) «потерянные» файлы: в Documents и ROMs (в корне и в любых чужих подпапках) — консоль по расширению
    NSArray *roots = [NSArray arrayWithObjects:[MRCatalog documents], [MRCatalog romsDir], nil];
    NSSet *skipTop = [NSSet setWithObjects:@"saves", @"states", @"system", @"cores", nil];
    for (NSString *root in roots) {
        BOOL isDocs = [root isEqualToString:[MRCatalog documents]];
        NSDirectoryEnumerator *en = [fm enumeratorAtPath:root];
        NSString *f;
        while ((f = [en nextObject])) {
            NSString *top = [[f pathComponents] objectAtIndex:0];
            if (isDocs && ([skipTop containsObject:top] || [top isEqualToString:@"ROMs"])) { [en skipDescendents]; continue; }
            if ([[f lastPathComponent] hasPrefix:@"."]) continue;
            NSString *full = [root stringByAppendingPathComponent:f];
            BOOL isDir = NO;
            [fm fileExistsAtPath:full isDirectory:&isDir];
            if (isDir) {
                if (!isDocs) { // внутри ROMs пропускаем уже разобранные папки консолей
                    BOOL known = NO;
                    for (NSDictionary *c in [MRCatalog consoles]) if ([[c objectForKey:@"folder"] isEqualToString:f]) known = YES;
                    if (known) [en skipDescendents];
                }
                continue;
            }
            if ([seen containsObject:full]) continue;
            NSString *e = [[f pathExtension] lowercaseString];
            if ([junk containsObject:e] || [[f lastPathComponent] hasPrefix:@"ПРОЧТИ"]) continue;
            NSString *key = [uniq objectForKey:e];
            if (key) {
                [seen addObject:full];
                [[gCache objectForKey:key] addObject:[NSDictionary dictionaryWithObjectsAndKeys:full, @"path", [[f lastPathComponent] stringByDeletingPathExtension], @"name", key, @"console", nil]];
            } else {
                [gUnknown addObject:[full substringFromIndex:[[MRCatalog documents] length] + 1]];
            }
        }
    }
    for (NSString *k in gCache) [[gCache objectForKey:k] sortUsingComparator:^NSComparisonResult(id a, id b) { return cmpName(a, b); }];
}

+ (NSArray *)gamesForConsole:(NSString *)key {
    [self build];
    if (key) return [gCache objectForKey:key] ? [gCache objectForKey:key] : [NSArray array];
    NSMutableArray *all = [NSMutableArray array];
    for (NSDictionary *c in [MRCatalog consoles]) [all addObjectsFromArray:[gCache objectForKey:[c objectForKey:@"key"]]];
    [all sortUsingComparator:^NSComparisonResult(id a, id b) { return cmpName(a, b); }];
    return all;
}

+ (int)countForConsole:(NSString *)key { return (int)[[self gamesForConsole:key] count]; }

+ (NSString *)diagnosticText {
    [self invalidate];
    [self build];
    NSMutableString *t = [NSMutableString stringWithString:@"ЧТО ВИДИТ ПРОГРАММА\n\n"];
    int total = 0;
    for (NSDictionary *c in [MRCatalog consoles]) total += [[gCache objectForKey:[c objectForKey:@"key"]] count];
    [t appendFormat:@"Найдено игр: %d\n\n", total];
    if (gFolderInfo.count) { [t appendString:@"Папки с файлами:\n"]; for (NSString *l in gFolderInfo) [t appendFormat:@"• %@\n", l]; [t appendString:@"\n"]; }
    for (NSDictionary *c in [MRCatalog consoles]) {
        NSArray *g = [gCache objectForKey:[c objectForKey:@"key"]];
        if (!g.count) continue;
        [t appendFormat:@"%@ — %d:\n", [c objectForKey:@"name"], (int)g.count];
        for (int i = 0; i < (int)g.count && i < 6; i++) [t appendFormat:@"   %@\n", [[g objectAtIndex:i] objectForKey:@"name"]];
        if (g.count > 6) [t appendString:@"   …\n"];
    }
    if (gUnknown.count) {
        [t appendFormat:@"\nНЕ РАСПОЗНАНО (%d) — программа не знает такой тип файла или он лежит не там:\n", (int)gUnknown.count];
        for (int i = 0; i < (int)gUnknown.count && i < 40; i++) [t appendFormat:@"• %@\n", [gUnknown objectAtIndex:i]];
        [t appendString:@"\nАрхивы .7z и .rar программа не открывает — распакуйте их на компьютере или упакуйте в .zip."];
    } else if (!total) {
        [t appendString:@"\nНи одного файла игры не найдено. Папка ROMs пуста и в «Документах» программы тоже ничего нет."];
    }
    return t;
}

+ (NSArray *)listForKey:(NSString *)k {
    NSArray *paths = [[NSUserDefaults standardUserDefaults] arrayForKey:k];
    NSMutableArray *r = [NSMutableArray array];
    for (NSDictionary *g in paths) {
        if (![g isKindOfClass:[NSDictionary class]]) continue;
        // после переустановки полный путь меняется — ищем игру заново по консоли и имени
        NSString *p = [g objectForKey:@"path"];
        if ([[NSFileManager defaultManager] fileExistsAtPath:p]) { [r addObject:g]; continue; }
        for (NSDictionary *x in [self gamesForConsole:[g objectForKey:@"console"]])
            if ([[x objectForKey:@"name"] isEqualToString:[g objectForKey:@"name"]]) { [r addObject:x]; break; }
    }
    return r;
}

+ (NSArray *)recentGames { return [self listForKey:@"recent"]; }
+ (NSArray *)favoriteGames { return [self listForKey:@"fav"]; }

+ (void)addRecent:(NSDictionary *)game {
    NSMutableArray *a = [NSMutableArray arrayWithArray:[[NSUserDefaults standardUserDefaults] arrayForKey:@"recent"]];
    for (NSInteger i = a.count - 1; i >= 0; i--) if ([[[a objectAtIndex:i] objectForKey:@"name"] isEqualToString:[game objectForKey:@"name"]] &&
        [[[a objectAtIndex:i] objectForKey:@"console"] isEqualToString:[game objectForKey:@"console"]]) [a removeObjectAtIndex:i];
    [a insertObject:game atIndex:0];
    while (a.count > 30) [a removeLastObject];
    [[NSUserDefaults standardUserDefaults] setObject:a forKey:@"recent"];
}

+ (BOOL)isFavorite:(NSDictionary *)game {
    for (NSDictionary *g in [[NSUserDefaults standardUserDefaults] arrayForKey:@"fav"])
        if ([[g objectForKey:@"name"] isEqualToString:[game objectForKey:@"name"]] && [[g objectForKey:@"console"] isEqualToString:[game objectForKey:@"console"]]) return YES;
    return NO;
}

+ (void)setFavorite:(BOOL)f game:(NSDictionary *)game {
    NSMutableArray *a = [NSMutableArray arrayWithArray:[[NSUserDefaults standardUserDefaults] arrayForKey:@"fav"]];
    for (NSInteger i = a.count - 1; i >= 0; i--)
        if ([[[a objectAtIndex:i] objectForKey:@"name"] isEqualToString:[game objectForKey:@"name"]] && [[[a objectAtIndex:i] objectForKey:@"console"] isEqualToString:[game objectForKey:@"console"]]) [a removeObjectAtIndex:i];
    if (f) [a addObject:game];
    [[NSUserDefaults standardUserDefaults] setObject:a forKey:@"fav"];
}
@end
