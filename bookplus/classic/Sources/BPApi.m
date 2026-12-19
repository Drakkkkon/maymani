#import "BPApi.h"

@implementation BPApi

+ (NSString *)address { return [[NSUserDefaults standardUserDefaults] stringForKey:@"bp_addr"] ?: @""; }
+ (NSString *)code { return [[NSUserDefaults standardUserDefaults] stringForKey:@"bp_code"] ?: @""; }
+ (void)setAddress:(NSString *)a code:(NSString *)c {
    NSUserDefaults *d = [NSUserDefaults standardUserDefaults];
    [d setObject:a forKey:@"bp_addr"];
    [d setObject:c forKey:@"bp_code"];
    [d synchronize];
}
+ (BOOL)configured { return [[self address] length] > 0; }

// Как в программе для Windows: берём цифры; у штрихкода (8 и больше цифр) отбрасываем последнюю (контрольную); убираем нули в начале.
+ (NSString *)parseCode:(NSString *)raw {
    NSString *v = [raw stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceAndNewlineCharacterSet]];
    if ([v length] == 0) return @"";
    NSCharacterSet *notDigits = [[NSCharacterSet decimalDigitCharacterSet] invertedSet];
    NSString *d = v;
    if ([v rangeOfCharacterFromSet:notDigits].location != NSNotFound) {
        // первая группа цифр из двух и больше
        NSMutableString *run = [NSMutableString string];
        d = @"";
        for (NSUInteger i = 0; i <= [v length]; i++) {
            unichar c = i < [v length] ? [v characterAtIndex:i] : ' ';
            if (c >= '0' && c <= '9') { [run appendFormat:@"%C", c]; }
            else { if ([run length] >= 2) { d = [NSString stringWithString:run]; break; } [run setString:@""]; }
        }
        if ([d length] == 0) return v;
    }
    if ([d length] >= 8) d = [d substringToIndex:[d length] - 1];
    return [NSString stringWithFormat:@"%lld", [d longLongValue]];
}

+ (NSString *)urlFor:(NSString *)path {
    NSString *base = [self address];
    while ([base hasSuffix:@"/"]) base = [base substringToIndex:[base length] - 1];
    if (![base hasPrefix:@"http://"] && ![base hasPrefix:@"https://"]) base = [@"http://" stringByAppendingString:base];
    NSString *sep = [path rangeOfString:@"?"].location == NSNotFound ? @"?" : @"&";
    NSString *code = CFBridgingRelease(CFURLCreateStringByAddingPercentEscapes(NULL, (__bridge CFStringRef)[self code], NULL, CFSTR("&=?+/"), kCFStringEncodingUTF8));
    return [NSString stringWithFormat:@"%@%@%@code=%@&client=ipad", base, path, sep, code];
}

+ (void)send:(NSString *)method path:(NSString *)path body:(NSDictionary *)body done:(BPDone)done {
    NSURL *url = [NSURL URLWithString:[self urlFor:path]];
    if (!url) { dispatch_async(dispatch_get_main_queue(), ^{ done(nil, @"Неверный адрес программы"); }); return; }
    NSMutableURLRequest *req = [NSMutableURLRequest requestWithURL:url cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:8];
    [req setHTTPMethod:method];
    if (body) {
        [req setHTTPBody:[NSJSONSerialization dataWithJSONObject:body options:0 error:NULL]];
        [req setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    }
    dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_DEFAULT, 0), ^{
        NSHTTPURLResponse *resp = nil; NSError *err = nil;
        NSData *data = [NSURLConnection sendSynchronousRequest:req returningResponse:&resp error:&err];
        NSDictionary *json = nil; NSString *msg = nil;
        if (!data) msg = @"Нет связи с программой на компьютере";
        else {
            id obj = [NSJSONSerialization JSONObjectWithData:data options:0 error:NULL];
            if ([obj isKindOfClass:[NSDictionary class]]) json = obj; else msg = @"Непонятный ответ программы";
            if ([resp statusCode] == 403) { json = nil; msg = @"Неверный код подключения"; }
        }
        dispatch_async(dispatch_get_main_queue(), ^{ done(json, msg); });
    });
}

+ (void)get:(NSString *)path done:(BPDone)done { [self send:@"GET" path:path body:nil done:done]; }
+ (void)post:(NSString *)path body:(NSDictionary *)body done:(BPDone)done { [self send:@"POST" path:path body:body done:done]; }

@end
