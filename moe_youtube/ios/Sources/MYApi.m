#import "MYApi.h"

static NSString *const kAddrKey = @"moe_server_address";
static NSString *const kQualityKey = @"moe_quality";

@implementation MYApi

+ (NSString *)serverAddress {
    NSString *s = [[NSUserDefaults standardUserDefaults] stringForKey:kAddrKey];
    return s ? s : @"";
}

+ (void)setServerAddress:(NSString *)address {
    NSString *s = [address stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
    [[NSUserDefaults standardUserDefaults] setObject:s forKey:kAddrKey];
    [[NSUserDefaults standardUserDefaults] synchronize];
}

+ (NSString *)baseURLString {
    NSString *s = [self serverAddress];
    if ([s length] == 0) return @"";
    NSString *lower = [s lowercaseString];
    if ([lower hasPrefix:@"http://"]) s = [s substringFromIndex:7];
    else if ([lower hasPrefix:@"https://"]) s = [s substringFromIndex:8];
    while ([s hasSuffix:@"/"]) s = [s substringToIndex:[s length] - 1];
    if ([s rangeOfString:@":"].location == NSNotFound) s = [s stringByAppendingString:@":8765"];
    return [@"http://" stringByAppendingString:s];
}

+ (NSInteger)quality {
    NSInteger q = [[NSUserDefaults standardUserDefaults] integerForKey:kQualityKey];
    return (q == 360 || q == 480 || q == 720) ? q : 720;
}

+ (void)setQuality:(NSInteger)q {
    [[NSUserDefaults standardUserDefaults] setInteger:q forKey:kQualityKey];
    [[NSUserDefaults standardUserDefaults] synchronize];
}

+ (NSURL *)URLForPath:(NSString *)path {
    NSString *base = [self baseURLString];
    if ([base length] == 0) return nil;
    return [NSURL URLWithString:[base stringByAppendingString:path]];
}

+ (NSString *)urlEncode:(NSString *)s {
    CFStringRef r = CFURLCreateStringByAddingPercentEscapes(
        NULL, (__bridge CFStringRef)s, NULL, CFSTR("!*'();:@&=+$,/?%#[]"), kCFStringEncodingUTF8);
    return (__bridge_transfer NSString *)r;
}

+ (void)getPath:(NSString *)path timeout:(NSTimeInterval)t completion:(MYApiCompletion)cb {
    NSURL *url = [self URLForPath:path];
    if (!url) {
        cb(nil, @"Не указан адрес сервера. Откройте «Настройки».");
        return;
    }
    NSURLRequest *req = [NSURLRequest requestWithURL:url
                                         cachePolicy:NSURLRequestReloadIgnoringLocalCacheData
                                     timeoutInterval:t];
    [NSURLConnection sendAsynchronousRequest:req
                                       queue:[NSOperationQueue mainQueue]
                           completionHandler:^(NSURLResponse *resp, NSData *data, NSError *err) {
        if (err || !data) {
            cb(nil, @"Нет связи с сервером. Проверьте адрес в настройках и что сервер запущен на ПК.");
            return;
        }
        NSError *jerr = nil;
        id obj = [NSJSONSerialization JSONObjectWithData:data options:0 error:&jerr];
        if (![obj isKindOfClass:[NSDictionary class]]) {
            cb(nil, @"Неожиданный ответ сервера.");
            return;
        }
        NSDictionary *d = (NSDictionary *)obj;
        NSInteger code = [resp isKindOfClass:[NSHTTPURLResponse class]] ? [(NSHTTPURLResponse *)resp statusCode] : 200;
        id e = [d objectForKey:@"error"];
        if (code >= 400 && [e isKindOfClass:[NSString class]] && [e length] > 0) {
            cb(d, e);
            return;
        }
        cb(d, nil);
    }];
}

+ (void)loadImagePath:(NSString *)path completion:(void (^)(UIImage *img))cb {
    NSURL *url = [self URLForPath:path];
    if (!url) { cb(nil); return; }
    NSURLRequest *req = [NSURLRequest requestWithURL:url
                                         cachePolicy:NSURLRequestUseProtocolCachePolicy
                                     timeoutInterval:30];
    [NSURLConnection sendAsynchronousRequest:req
                                       queue:[NSOperationQueue mainQueue]
                           completionHandler:^(NSURLResponse *resp, NSData *data, NSError *err) {
        cb((data && !err) ? [UIImage imageWithData:data] : nil);
    }];
}

+ (NSString *)formatBytes:(unsigned long long)b {
    // Без 64-битного деления и преобразований: на iOS 5 нужных библиотечных функций может не быть.
    unsigned int kb = (unsigned int)(b >> 10);              // килобайты (хватает до 4 ТБ)
    if (kb < 1024U) return [NSString stringWithFormat:@"%u КБ", kb];
    float mb = (float)kb / 1024.0f;
    if (mb < 1024.0f) return [NSString stringWithFormat:@"%.1f МБ", mb];
    return [NSString stringWithFormat:@"%.2f ГБ", mb / 1024.0f];
}

+ (NSString *)durationString:(NSInteger)s {
    if (s <= 0) return @"";
    NSInteger h = s / 3600, m = (s % 3600) / 60, c = s % 60;
    if (h > 0) return [NSString stringWithFormat:@"%d:%02d:%02d", (int)h, (int)m, (int)c];
    return [NSString stringWithFormat:@"%d:%02d", (int)m, (int)c];
}

+ (NSString *)agoString:(NSInteger)s {
    if (s < 90) return @"только что";
    if (s < 3600) return [NSString stringWithFormat:@"%d мин назад", (int)(s / 60)];
    if (s < 86400) return [NSString stringWithFormat:@"%d ч назад", (int)(s / 3600)];
    if (s < 86400 * 30) return [NSString stringWithFormat:@"%d дн. назад", (int)(s / 86400)];
    return [NSString stringWithFormat:@"%d мес. назад", (int)(s / (86400 * 30))];
}

@end
