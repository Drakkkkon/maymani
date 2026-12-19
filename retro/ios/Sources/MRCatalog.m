#import "MRCatalog.h"
#import "MRVersion.h"

BOOL MRPref(NSString *key, BOOL def) {
    NSUserDefaults *d = [NSUserDefaults standardUserDefaults];
    if ([d objectForKey:key] == nil) return def;
    return [d boolForKey:key];
}
void MRSetPref(NSString *key, BOOL v) { [[NSUserDefaults standardUserDefaults] setBool:v forKey:key]; }
float MRPrefF(NSString *key, float def) {
    NSUserDefaults *d = [NSUserDefaults standardUserDefaults];
    if ([d objectForKey:key] == nil) return def;
    return [d floatForKey:key];
}
void MRSetPrefF(NSString *key, float v) { [[NSUserDefaults standardUserDefaults] setFloat:v forKey:key]; }

static NSDictionary *gRoot = nil;
static NSMutableArray *gUserCores = nil;

@implementation MRCatalog

+ (NSString *)version { return MR_APP_VERSION; }

+ (NSDictionary *)root {
    if (!gRoot) {
        NSString *p = [[[NSBundle mainBundle] resourcePath] stringByAppendingPathComponent:@"Cores/cores.json"];
        NSData *d = [NSData dataWithContentsOfFile:p];
        id o = d ? [NSJSONSerialization JSONObjectWithData:d options:0 error:nil] : nil;
        gRoot = [o isKindOfClass:[NSDictionary class]] ? o : [NSDictionary dictionary];
    }
    return gRoot;
}

+ (NSArray *)consoles { NSArray *a = [[self root] objectForKey:@"consoles"]; return a ? a : [NSArray array]; }

+ (NSDictionary *)consoleForKey:(NSString *)key {
    for (NSDictionary *c in [self consoles]) if ([[c objectForKey:@"key"] isEqualToString:key]) return c;
    return nil;
}

+ (void)rescanUserCores {
    gUserCores = [NSMutableArray array];
    NSString *dir = [[self documents] stringByAppendingPathComponent:@"cores"];
    for (NSString *f in [[NSFileManager defaultManager] contentsOfDirectoryAtPath:dir error:nil]) {
        if (![f hasSuffix:@"_libretro_ios.dylib"]) continue;
        NSString *cid = [f substringToIndex:f.length - [@"_libretro_ios.dylib" length]];
        if ([self coreInBundle:cid]) continue;
        NSDictionary *attr = [[NSFileManager defaultManager] attributesOfItemAtPath:[dir stringByAppendingPathComponent:f] error:nil];
        // консоль берём из каталога, если ядро в нём известно, иначе кладём в «Другие»
        NSString *con = @"other";
        for (NSDictionary *k in [[self root] objectForKey:@"cores"]) if ([[k objectForKey:@"id"] isEqualToString:cid]) con = [k objectForKey:@"console"];
        [gUserCores addObject:[NSDictionary dictionaryWithObjectsAndKeys:cid, @"id", con, @"console", @"Добавлено вручную", @"note",
                               [attr objectForKey:NSFileSize], @"bytes", [NSNumber numberWithBool:YES], @"user", nil]];
    }
}

+ (NSDictionary *)coreInBundle:(NSString *)cid {
    for (NSDictionary *k in [[self root] objectForKey:@"cores"]) if ([[k objectForKey:@"id"] isEqualToString:cid]) return k;
    return nil;
}

+ (NSArray *)coresForConsole:(NSString *)key {
    if (!gUserCores) [self rescanUserCores];
    NSMutableArray *r = [NSMutableArray array];
    for (NSDictionary *k in [[self root] objectForKey:@"cores"]) if ([[k objectForKey:@"console"] isEqualToString:key]) [r addObject:k];
    for (NSDictionary *k in gUserCores) if ([[k objectForKey:@"console"] isEqualToString:key]) [r addObject:k];
    return r;
}

+ (NSDictionary *)coreForId:(NSString *)cid {
    NSDictionary *k = [self coreInBundle:cid];
    if (k) return k;
    if (!gUserCores) [self rescanUserCores];
    for (NSDictionary *u in gUserCores) if ([[u objectForKey:@"id"] isEqualToString:cid]) return u;
    return nil;
}

+ (NSString *)selectedCoreIdForConsole:(NSString *)key {
    NSString *s = [[NSUserDefaults standardUserDefaults] stringForKey:[@"core." stringByAppendingString:key]];
    if (s && [self coreForId:s]) return s;
    NSArray *cs = [self coresForConsole:key];
    for (NSDictionary *k in cs) if ([[k objectForKey:@"rec"] boolValue]) return [k objectForKey:@"id"];
    return cs.count ? [[cs objectAtIndex:0] objectForKey:@"id"] : nil;
}

+ (void)selectCore:(NSString *)cid forConsole:(NSString *)key {
    [[NSUserDefaults standardUserDefaults] setObject:cid forKey:[@"core." stringByAppendingString:key]];
}

+ (NSString *)pathForCore:(NSString *)cid {
    NSString *n = [cid stringByAppendingString:@"_libretro_ios.dylib"];
    NSString *p = [[[[NSBundle mainBundle] resourcePath] stringByAppendingPathComponent:@"Cores"] stringByAppendingPathComponent:n];
    if ([[NSFileManager defaultManager] fileExistsAtPath:p]) return p;
    p = [[[self documents] stringByAppendingPathComponent:@"cores"] stringByAppendingPathComponent:n];
    return [[NSFileManager defaultManager] fileExistsAtPath:p] ? p : nil;
}

+ (int)installedCoreCount {
    if (!gUserCores) [self rescanUserCores];
    return (int)([[[self root] objectForKey:@"cores"] count] + gUserCores.count);
}

+ (long long)installedCoreBytes {
    long long t = 0;
    for (NSDictionary *k in [[self root] objectForKey:@"cores"]) t += [[k objectForKey:@"bytes"] longLongValue];
    for (NSDictionary *k in gUserCores) t += [[k objectForKey:@"bytes"] longLongValue];
    return t;
}

+ (NSString *)documents {
    return [NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES) objectAtIndex:0];
}
+ (NSString *)romsDir { return [[self documents] stringByAppendingPathComponent:@"ROMs"]; }
+ (NSString *)savesDir { return [[self documents] stringByAppendingPathComponent:@"saves"]; }
+ (NSString *)statesDir { return [[self documents] stringByAppendingPathComponent:@"states"]; }
+ (NSString *)systemDir { return [[self documents] stringByAppendingPathComponent:@"system"]; }

+ (void)prepareFolders {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSMutableArray *dirs = [NSMutableArray arrayWithObjects:[self savesDir], [self statesDir], [self systemDir],
                            [[self documents] stringByAppendingPathComponent:@"cores"], nil];
    for (NSDictionary *c in [self consoles]) [dirs addObject:[[self romsDir] stringByAppendingPathComponent:[c objectForKey:@"folder"]]];
    for (NSString *d in dirs) [fm createDirectoryAtPath:d withIntermediateDirectories:YES attributes:nil error:nil];
    NSString *readme = [[self documents] stringByAppendingPathComponent:@"ПРОЧТИ_МЕНЯ.txt"];
    if (![fm fileExistsAtPath:readme]) {
        NSString *t = @"Мое_ретро: куда что класть\n\n"
        @"ROMs/<консоль>/ — игры (например ROMs/NES, ROMs/SNES, ROMs/PlayStation).\n"
        @"system/ — BIOS (для PlayStation: scph1001.bin, scph5501.bin и т. п.; без BIOS работает упрощённый режим).\n"
        @"cores/ — свои ядра libretro вида имя_libretro_ios.dylib (только armv7, iOS 5).\n"
        @"saves/ — сохранения игр, states/ — быстрые сохранения.\n\n"
        @"Класть файлы можно через iTunes (вкладка «Программы» → Общие файлы), Filza или по SSH.\n";
        [t writeToFile:readme atomically:YES encoding:NSUTF8StringEncoding error:nil];
    }
}

+ (UIColor *)colorFromHex:(NSString *)hex {
    unsigned v = 0;
    [[NSScanner scannerWithString:hex] scanHexInt:&v];
    return [UIColor colorWithRed:((v >> 16) & 255) / 255.0 green:((v >> 8) & 255) / 255.0 blue:(v & 255) / 255.0 alpha:1];
}
@end
