#import "MRLibrary.h"
#import "MRCatalog.h"

static NSMutableDictionary *gCache = nil;

@implementation MRLibrary

+ (void)invalidate { gCache = nil; }

+ (NSArray *)scanConsole:(NSDictionary *)c {
    NSString *key = [c objectForKey:@"key"];
    NSArray *hit = [gCache objectForKey:key];
    if (hit) return hit;
    NSString *dir = [[MRCatalog romsDir] stringByAppendingPathComponent:[c objectForKey:@"folder"]];
    NSMutableSet *ext = [NSMutableSet set];
    for (NSString *e in [c objectForKey:@"ext"]) [ext addObject:e];
    NSMutableArray *r = [NSMutableArray array];
    NSDirectoryEnumerator *en = [[NSFileManager defaultManager] enumeratorAtPath:dir];
    NSString *f;
    while ((f = [en nextObject])) {
        if ([[f lastPathComponent] hasPrefix:@"."]) continue;
        if (![ext containsObject:[[f pathExtension] lowercaseString]]) continue;
        NSString *full = [dir stringByAppendingPathComponent:f];
        BOOL isDir = NO;
        [[NSFileManager defaultManager] fileExistsAtPath:full isDirectory:&isDir];
        if (isDir) continue;
        [r addObject:[NSDictionary dictionaryWithObjectsAndKeys:full, @"path",
                      [[[f lastPathComponent] stringByDeletingPathExtension] copy], @"name", key, @"console", nil]];
    }
    [r sortUsingComparator:^NSComparisonResult(id a, id b) {
        return [[a objectForKey:@"name"] compare:[b objectForKey:@"name"] options:NSCaseInsensitiveSearch | NSNumericSearch];
    }];
    if (!gCache) gCache = [NSMutableDictionary dictionary];
    [gCache setObject:r forKey:key];
    return r;
}

+ (NSArray *)gamesForConsole:(NSString *)key {
    if (key) { NSDictionary *c = [MRCatalog consoleForKey:key]; return c ? [self scanConsole:c] : [NSArray array]; }
    NSMutableArray *all = [NSMutableArray array];
    for (NSDictionary *c in [MRCatalog consoles]) [all addObjectsFromArray:[self scanConsole:c]];
    [all sortUsingComparator:^NSComparisonResult(id a, id b) {
        return [[a objectForKey:@"name"] compare:[b objectForKey:@"name"] options:NSCaseInsensitiveSearch | NSNumericSearch];
    }];
    return all;
}

+ (int)countForConsole:(NSString *)key { return (int)[[self gamesForConsole:key] count]; }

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
