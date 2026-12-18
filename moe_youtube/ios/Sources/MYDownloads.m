#import "MYDownloads.h"
#import "MYApi.h"
#import "MYStore.h"
#import <UIKit/UIKit.h>

NSString *const MYDownloadsChanged = @"MYDownloadsChanged";
static NSString *const kDLKey = @"moe_downloads";

@interface MYDownloads () <NSURLConnectionDataDelegate>
@end

@implementation MYDownloads {
    NSMutableArray *_items;
    NSMutableDictionary *_active;
    NSURLConnection *_conn;
    NSFileHandle *_fh;
    unsigned long long _have;
    unsigned long long _total;
    NSTimeInterval _lastNotify;
    UIBackgroundTaskIdentifier _bg;
}

+ (MYDownloads *)shared {
    static MYDownloads *d = nil;
    if (!d) d = [[MYDownloads alloc] init];
    return d;
}

- (id)init {
    self = [super init];
    if (self) {
        _bg = UIBackgroundTaskInvalid;
        _items = [[NSMutableArray alloc] init];
        NSArray *saved = [[NSUserDefaults standardUserDefaults] arrayForKey:kDLKey];
        for (NSDictionary *d in saved) {
            NSMutableDictionary *m = [NSMutableDictionary dictionaryWithDictionary:d];
            NSString *st = [m objectForKey:@"state"];
            if ([st isEqualToString:@"preparing"] || [st isEqualToString:@"downloading"]) [m setObject:@"queued" forKey:@"state"];
            [_items addObject:m];
        }
    }
    return self;
}

- (NSString *)dir {
    NSArray *docs = NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES);
    NSString *d = [[docs objectAtIndex:0] stringByAppendingPathComponent:@"MoeDownloads"];
    [[NSFileManager defaultManager] createDirectoryAtPath:d withIntermediateDirectories:YES attributes:nil error:nil];
    return d;
}

- (NSString *)finalPathFor:(NSDictionary *)it {
    BOOL audio = [[it objectForKey:@"audio"] boolValue];
    return [[self dir] stringByAppendingPathComponent:
            [NSString stringWithFormat:@"%@%@", [it objectForKey:@"id"], audio ? @".m4a" : @".mp4"]];
}

- (NSString *)partPathFor:(NSDictionary *)it { return [[self finalPathFor:it] stringByAppendingString:@".part"]; }

- (NSArray *)items { return _items; }

- (void)save {
    NSMutableArray *out = [NSMutableArray array];
    for (NSDictionary *d in _items) [out addObject:[NSDictionary dictionaryWithDictionary:d]];
    [[NSUserDefaults standardUserDefaults] setObject:out forKey:kDLKey];
    [[NSUserDefaults standardUserDefaults] synchronize];
}

- (void)notifyForce:(BOOL)force {
    NSTimeInterval now = [NSDate timeIntervalSinceReferenceDate];
    if (!force && now - _lastNotify < 0.4) return;
    _lastNotify = now;
    [[NSNotificationCenter defaultCenter] postNotificationName:MYDownloadsChanged object:nil];
}

- (NSMutableDictionary *)findId:(NSString *)vid audio:(BOOL)audio {
    for (NSMutableDictionary *d in _items) {
        if ([[d objectForKey:@"id"] isEqual:vid] && [[d objectForKey:@"audio"] boolValue] == audio) return d;
    }
    return nil;
}

- (NSString *)localPathForItem:(NSDictionary *)item {
    if (![[item objectForKey:@"state"] isEqualToString:@"done"]) return nil;
    NSString *p = [self finalPathFor:item];
    return [[NSFileManager defaultManager] fileExistsAtPath:p] ? p : nil;
}

- (unsigned long long)totalBytes {
    unsigned long long sum = 0;
    NSFileManager *fm = [NSFileManager defaultManager];
    for (NSString *n in [fm contentsOfDirectoryAtPath:[self dir] error:nil]) {
        NSDictionary *a = [fm attributesOfItemAtPath:[[self dir] stringByAppendingPathComponent:n] error:nil];
        sum += [[a objectForKey:NSFileSize] unsignedLongLongValue];
    }
    return sum;
}

// ---------------------------------------------------------------- управление очередью

- (void)addItem:(NSDictionary *)videoItem audioOnly:(BOOL)audio {
    NSString *vid = [videoItem objectForKey:@"id"];
    if ([vid length] != 11) return;
    NSMutableDictionary *ex = [self findId:vid audio:audio];
    if (ex) {
        if ([[ex objectForKey:@"state"] isEqualToString:@"error"]) [self retry:ex];
        return;
    }
    NSMutableDictionary *m = [NSMutableDictionary dictionaryWithDictionary:[MYStore cleanItem:videoItem]];
    [m setObject:[NSNumber numberWithBool:audio] forKey:@"audio"];
    [m setObject:[NSNumber numberWithInteger:audio ? 0 : [MYApi quality]] forKey:@"q"];
    [m setObject:@"queued" forKey:@"state"];
    [m setObject:[NSNumber numberWithInt:0] forKey:@"percent"];
    [_items insertObject:m atIndex:0];
    [self save];
    [self notifyForce:YES];
    [self pump];
}

- (void)retry:(NSDictionary *)item {
    NSMutableDictionary *m = [self findId:[item objectForKey:@"id"] audio:[[item objectForKey:@"audio"] boolValue]];
    if (!m || m == _active) return;
    if ([[m objectForKey:@"state"] isEqualToString:@"done"]) return;
    [m setObject:@"queued" forKey:@"state"];
    [m removeObjectForKey:@"error"];
    [self save];
    [self notifyForce:YES];
    [self pump];
}

- (void)remove:(NSDictionary *)item {
    NSMutableDictionary *m = [self findId:[item objectForKey:@"id"] audio:[[item objectForKey:@"audio"] boolValue]];
    if (!m) return;
    if (m == _active) [self abortActive];
    NSFileManager *fm = [NSFileManager defaultManager];
    [fm removeItemAtPath:[self finalPathFor:m] error:nil];
    [fm removeItemAtPath:[self partPathFor:m] error:nil];
    [_items removeObject:m];
    [self save];
    [self notifyForce:YES];
    [self pump];
}

- (void)resumePending {
    [self pump];
}

- (void)abortActive {
    [NSObject cancelPreviousPerformRequestsWithTarget:self selector:@selector(pollPrepare) object:nil];
    [_conn cancel];
    _conn = nil;
    [_fh closeFile];
    _fh = nil;
    _active = nil;
}

- (void)beginBackground {
    if (_bg != UIBackgroundTaskInvalid) return;
    _bg = [[UIApplication sharedApplication] beginBackgroundTaskWithExpirationHandler:^{
        [[UIApplication sharedApplication] endBackgroundTask:_bg];
        _bg = UIBackgroundTaskInvalid;
    }];
}

- (void)endBackground {
    if (_bg == UIBackgroundTaskInvalid) return;
    [[UIApplication sharedApplication] endBackgroundTask:_bg];
    _bg = UIBackgroundTaskInvalid;
}

- (void)pump {
    if (_active) return;
    if ([[MYApi serverAddress] length] == 0) return;
    for (NSMutableDictionary *d in _items) {
        if ([[d objectForKey:@"state"] isEqualToString:@"queued"]) {
            _active = d;
            [d setObject:@"preparing" forKey:@"state"];
            [d setObject:[NSNumber numberWithInt:0] forKey:@"percent"];
            [self beginBackground];
            [self save];
            [self notifyForce:YES];
            [self pollPrepare];
            return;
        }
    }
    [self endBackground];
}

- (void)fail:(NSMutableDictionary *)it text:(NSString *)t {
    [it setObject:@"error" forKey:@"state"];
    [it setObject:(t ? t : @"Ошибка") forKey:@"error"];
    if (it == _active) {
        [_conn cancel]; _conn = nil;
        [_fh closeFile]; _fh = nil;
        _active = nil;
    }
    [self save];
    [self notifyForce:YES];
    [self pump];
}

// ---------------------------------------------------------------- шаг 1: сервер готовит файл целиком

- (void)pollPrepare {
    NSMutableDictionary *it = _active;
    if (!it) return;
    NSString *path = [NSString stringWithFormat:@"/api/status?id=%@&q=%d&full=1", [it objectForKey:@"id"],
                      [[it objectForKey:@"q"] intValue]];
    [MYApi getPath:path timeout:30 completion:^(NSDictionary *j, NSString *err) {
        if (_active != it) return;
        if (err) { [self fail:it text:err]; return; }
        NSString *state = [j objectForKey:@"state"];
        if ([state isEqualToString:@"ready"]) {
            [self beginTransfer:it urlPath:[j objectForKey:@"url"]];
            return;
        }
        if ([state isEqualToString:@"error"]) {
            NSString *e = [j objectForKey:@"error"];
            [self fail:it text:([e length] ? e : @"Сервер не смог подготовить файл")];
            return;
        }
        [it setObject:[NSNumber numberWithInt:[[j objectForKey:@"percent"] intValue]] forKey:@"percent"];
        [self notifyForce:NO];
        [self performSelector:@selector(pollPrepare) withObject:nil afterDelay:1.5];
    }];
}

// ---------------------------------------------------------------- шаг 2: скачивание на iPad с докачкой

- (void)beginTransfer:(NSMutableDictionary *)it urlPath:(NSString *)urlPath {
    NSURL *url = [MYApi URLForPath:urlPath];
    if (!url) { [self fail:it text:@"Сервер не вернул адрес файла"]; return; }
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *part = [self partPathFor:it];
    if (![fm fileExistsAtPath:part]) [fm createFileAtPath:part contents:nil attributes:nil];
    _have = [[[fm attributesOfItemAtPath:part error:nil] objectForKey:NSFileSize] unsignedLongLongValue];
    _total = 0;
    _fh = [NSFileHandle fileHandleForWritingAtPath:part];
    if (!_fh) { [self fail:it text:@"Не удалось открыть файл на iPad"]; return; }
    [_fh seekToEndOfFile];

    NSMutableURLRequest *req = [NSMutableURLRequest requestWithURL:url cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:60];
    if (_have > 0) [req setValue:[NSString stringWithFormat:@"bytes=%llu-", _have] forHTTPHeaderField:@"Range"];
    [it setObject:@"downloading" forKey:@"state"];
    [it setObject:[NSNumber numberWithInt:0] forKey:@"percent"];
    [self save];
    [self notifyForce:YES];
    _conn = [[NSURLConnection alloc] initWithRequest:req delegate:self startImmediately:NO];
    [_conn scheduleInRunLoop:[NSRunLoop mainRunLoop] forMode:NSRunLoopCommonModes];
    [_conn start];
}

- (void)connection:(NSURLConnection *)c didReceiveResponse:(NSURLResponse *)resp {
    if (c != _conn || !_active) return;
    NSInteger code = [resp isKindOfClass:[NSHTTPURLResponse class]] ? [(NSHTTPURLResponse *)resp statusCode] : 200;
    if (code == 416) {            // файл на iPad уже целиком
        [c cancel];
        _conn = nil;
        [_fh closeFile]; _fh = nil;
        [self finishActive];
        return;
    }
    if (code >= 400) {
        [c cancel];
        [self fail:_active text:[NSString stringWithFormat:@"Сервер ответил кодом %d", (int)code]];
        return;
    }
    if (code == 200 && _have > 0) {   // сервер не поддержал докачку — начинаем с нуля
        [_fh truncateFileAtOffset:0];
        _have = 0;
    }
    long long len = [resp expectedContentLength];
    _total = (len > 0) ? (unsigned long long)len + _have : 0;
}

- (void)connection:(NSURLConnection *)c didReceiveData:(NSData *)data {
    if (c != _conn || !_active) return;
    @try { [_fh writeData:data]; }
    @catch (NSException *e) {
        [c cancel];
        [self fail:_active text:@"Не хватает места на iPad или файл недоступен"];
        return;
    }
    _have += [data length];
    NSMutableDictionary *it = _active;
    [it setObject:[NSNumber numberWithUnsignedLongLong:_have] forKey:@"bytes"];
    [it setObject:[NSNumber numberWithUnsignedLongLong:_total] forKey:@"total"];
    if (_total > 0) {
        float frac = (float)(unsigned int)(_have >> 10) / (float)(unsigned int)(_total >> 10 ? (_total >> 10) : 1);
        [it setObject:[NSNumber numberWithInt:(int)(frac * 100.0f)] forKey:@"percent"];
    }
    [self notifyForce:NO];
}

- (void)connectionDidFinishLoading:(NSURLConnection *)c {
    if (c != _conn || !_active) return;
    _conn = nil;
    [_fh closeFile]; _fh = nil;
    if (_total > 0 && _have < _total) {
        [self fail:_active text:@"Загрузка оборвалась — нажмите, чтобы продолжить"];
        return;
    }
    [self finishActive];
}

- (void)connection:(NSURLConnection *)c didFailWithError:(NSError *)error {
    if (c != _conn || !_active) return;
    _conn = nil;
    [_fh closeFile]; _fh = nil;
    [self fail:_active text:@"Связь с сервером прервалась — нажмите, чтобы продолжить"];
}

- (void)finishActive {
    NSMutableDictionary *it = _active;
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *final = [self finalPathFor:it];
    [fm removeItemAtPath:final error:nil];
    [fm moveItemAtPath:[self partPathFor:it] toPath:final error:nil];
    unsigned long long sz = [[[fm attributesOfItemAtPath:final error:nil] objectForKey:NSFileSize] unsignedLongLongValue];
    [it setObject:@"done" forKey:@"state"];
    [it setObject:[NSNumber numberWithInt:100] forKey:@"percent"];
    [it setObject:[NSNumber numberWithUnsignedLongLong:sz] forKey:@"bytes"];
    _active = nil;
    [self save];
    [self notifyForce:YES];
    [self pump];
}

@end
