#import "MCStation.h"
#import "MCStore.h"
#import "MCDiscovery.h"

NSString *const MCStationChanged = @"MCStationChanged";
static NSString *const kLastHost = @"mc.lasthost", *const kDevId = @"mc.devid";

static NSString *Safe(NSString *s) {
    NSMutableString *m = [NSMutableString string];
    for (NSUInteger i = 0; i < [s length]; i++) {
        unichar c = [s characterAtIndex:i];
        [m appendString:(c < 32 || strchr("/\\:*?\"<>|", c < 128 ? (int)c : 'a')) ? @"_" : [NSString stringWithCharacters:&c length:1]];
    }
    NSString *t = [m stringByTrimmingCharactersInSet:[NSCharacterSet characterSetWithCharactersInString:@" ."]];
    if ([t length] > 100) t = [t substringToIndex:100];
    return [t length] ? t : @"book";
}

static NSString *Bytes(unsigned long long b) {
    if (b >= 1073741824ULL) return [NSString stringWithFormat:@"%.1f ГБ", b / 1073741824.0];
    if (b >= 1048576ULL) return [NSString stringWithFormat:@"%.1f МБ", b / 1048576.0];
    return [NSString stringWithFormat:@"%llu КБ", MAX(1ULL, b / 1024)];
}

@interface MCStation () <NSURLConnectionDataDelegate>
@end

@implementation MCStation {
    NSMutableArray *_pending;        // [{id, rev, name, series, file, size}]
    NSURLConnection *_conn;
    NSFileHandle *_fh;
    NSString *_partPath, *_destPath;
    unsigned long long _got, _expect, _doneBytes, _allBytes;
    NSMutableDictionary *_cur;
    UIBackgroundTaskIdentifier _bg;
    BOOL _busyRefresh, _cancelled, _autoGo;
}
@synthesize status = _status, host = _host, name = _name, version = _version, errorText = _errorText, pendingCount = _pendingCount,
    pendingBytes = _pendingBytes, totalOnStation = _totalOnStation, downloading = _downloading, doneCount = _doneCount,
    totalCount = _totalCount, failedCount = _failedCount, currentName = _currentName, currentProgress = _currentProgress;

+ (MCStation *)shared {
    static MCStation *s; static dispatch_once_t once;
    dispatch_once(&once, ^{ s = [[MCStation alloc] init]; });
    return s;
}
- (id)init { if ((self = [super init])) { _pending = [NSMutableArray array]; _bg = UIBackgroundTaskInvalid; } return self; }

- (void)changed { [[NSNotificationCenter defaultCenter] postNotificationName:MCStationChanged object:self]; }

- (float)overallProgress {
    if (!_allBytes) return 0;
    return MIN(1.0f, (float)((double)(_doneBytes + _got) / (double)_allBytes));
}

#pragma mark - список синхронизации

- (NSString *)syncPath {
    NSString *lib = [NSSearchPathForDirectoriesInDomains(NSLibraryDirectory, NSUserDomainMask, YES) objectAtIndex:0];
    NSString *dir = [lib stringByAppendingPathComponent:@"MoeComics"];
    [[NSFileManager defaultManager] createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:nil];
    return [dir stringByAppendingPathComponent:@"sync.plist"];
}
- (NSMutableDictionary *)loadSync { return [NSMutableDictionary dictionaryWithContentsOfFile:[self syncPath]] ?: [NSMutableDictionary dictionary]; }

- (BOOL)hasLocal:(NSString *)iid rev:(NSString *)rev sync:(NSDictionary *)sync {
    NSDictionary *e = [sync objectForKey:iid];
    if (!e || ![[e objectForKey:@"rev"] isEqualToString:rev]) return NO;
    if ([[e objectForKey:@"deleted"] boolValue]) return YES;
    return [[NSFileManager defaultManager] fileExistsAtPath:[[MCStore shared].docs stringByAppendingPathComponent:[e objectForKey:@"rel"]]];
}

- (NSString *)deviceId {
    NSString *d = [[NSUserDefaults standardUserDefaults] stringForKey:kDevId];
    if (!d) {
        CFUUIDRef u = CFUUIDCreate(NULL); NSString *s = (__bridge_transfer NSString *)CFUUIDCreateString(NULL, u); CFRelease(u);
        d = [@"ipad-" stringByAppendingString:[[s lowercaseString] substringToIndex:8]];
        [[NSUserDefaults standardUserDefaults] setObject:d forKey:kDevId];
    }
    return d;
}

- (NSURL *)urlForPath:(NSString *)p { return [NSURL URLWithString:[NSString stringWithFormat:@"http://%@%@", _host, p]]; }

#pragma mark - поиск станции и список

- (void)refresh { _autoGo = NO; [self startRefresh]; }
- (void)refreshQuietly { _autoGo = [MCStore shared].autoDownload; [self startRefresh]; }

- (void)setStatus:(MCStationStatus)s { _status = s; [self changed]; }

- (void)startRefresh {
    if (_busyRefresh || _downloading) return;
    _busyRefresh = YES; _errorText = nil;
    [self setStatus:MCStationSearching];
    NSMutableArray *cands = [NSMutableArray array];
    NSString *man = [[MCStore shared].stationAddress stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceCharacterSet]];
    if ([man length]) [cands addObject:man];
    NSString *last = [[NSUserDefaults standardUserDefaults] stringForKey:kLastHost];
    if ([last length] && ![cands containsObject:last]) [cands addObject:last];
    [self tryCandidates:cands index:0];
}

- (void)tryCandidates:(NSMutableArray *)c index:(NSUInteger)i {
    if (i >= [c count]) {
        BOOL manual = [[[MCStore shared].stationAddress stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceCharacterSet]] length] > 0;
        if (manual) { [self fail:@"Станция по этому адресу не отвечает. Проверьте адрес и что программа запущена." status:MCStationNotFound]; return; }
        [MCDiscovery discoverWithTimeout:3.5 completion:^(NSString *hostPort, NSString *srvName) {
            if (!hostPort) { [self fail:@"Станция не найдена. Включите «Мое_станция» на компьютере и подключите iPad к той же сети Wi-Fi." status:MCStationNotFound]; return; }
            [self ping:hostPort next:^(BOOL ok) {
                if (ok) [self connected:hostPort];
                else [self fail:@"Станция ответила, но не открывается." status:MCStationNotFound];
            }];
        }];
        return;
    }
    [self ping:[c objectAtIndex:i] next:^(BOOL ok) {
        if (ok) [self connected:[c objectAtIndex:i]]; else [self tryCandidates:c index:i + 1];
    }];
}

- (void)ping:(NSString *)hostPort next:(void (^)(BOOL))cb {
    NSURL *u = [NSURL URLWithString:[NSString stringWithFormat:@"http://%@/api/ping", hostPort]];
    NSMutableURLRequest *r = [NSMutableURLRequest requestWithURL:u cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:3];
    [NSURLConnection sendAsynchronousRequest:r queue:[NSOperationQueue mainQueue] completionHandler:^(NSURLResponse *resp, NSData *data, NSError *err) {
        NSDictionary *j = data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:nil] : nil;
        if ([j isKindOfClass:[NSDictionary class]] && [[j objectForKey:@"app"] isEqualToString:@"moe_youtube"]) {
            _name = [j objectForKey:@"name"] ?: @""; _version = [j objectForKey:@"version"] ?: @"";
            if (![[j objectForKey:@"lib"] boolValue]) { [self fail:@"Станция старой версии: обновите «Мое_ютуб сервер» до «Мое_станция» 0.6 или новее." status:MCStationOld]; return; }
            cb(YES);
        } else cb(NO);
    }];
}

- (void)fail:(NSString *)text status:(MCStationStatus)s {
    _busyRefresh = NO; _errorText = text; _host = nil; _pendingCount = 0; _pendingBytes = 0; _totalOnStation = 0; [_pending removeAllObjects];
    [self setStatus:s];
}

- (void)connected:(NSString *)hostPort {
    _host = hostPort;
    [[NSUserDefaults standardUserDefaults] setObject:hostPort forKey:kLastHost];
    NSMutableDictionary *sync = [self loadSync];
    NSMutableDictionary *have = [NSMutableDictionary dictionary];
    for (NSString *k in sync) {
        NSDictionary *e = [sync objectForKey:k];
        if ([self hasLocal:k rev:[e objectForKey:@"rev"] sync:sync]) [have setObject:[e objectForKey:@"rev"] forKey:k];
    }
    NSDictionary *body = [NSDictionary dictionaryWithObjectsAndKeys:[self deviceId], @"d", [[UIDevice currentDevice] name], @"n", @"comics", @"app", have, @"have", nil];
    NSMutableURLRequest *r = [NSMutableURLRequest requestWithURL:[self urlForPath:@"/api/lib/sync"] cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:45];
    r.HTTPMethod = @"POST";
    [r setValue:@"application/json" forHTTPHeaderField:@"Content-Type"];
    r.HTTPBody = [NSJSONSerialization dataWithJSONObject:body options:0 error:nil];
    [NSURLConnection sendAsynchronousRequest:r queue:[NSOperationQueue mainQueue] completionHandler:^(NSURLResponse *resp, NSData *data, NSError *err) {
        NSDictionary *j = data ? [NSJSONSerialization JSONObjectWithData:data options:0 error:nil] : nil;
        if (![j isKindOfClass:[NSDictionary class]] || ![j objectForKey:@"items"]) { [self fail:@"Станция не прислала список книг." status:MCStationNotFound]; return; }
        [_pending removeAllObjects];
        NSArray *items = [j objectForKey:@"items"];
        _totalOnStation = (NSInteger)[items count]; _pendingBytes = 0;
        for (NSDictionary *it in items) {
            NSString *iid = [it objectForKey:@"id"], *rev = [it objectForKey:@"rev"];
            NSArray *files = [it objectForKey:@"files"];
            if (![iid length] || ![files count] || [self hasLocal:iid rev:rev sync:sync]) continue;
            NSDictionary *f0 = [files objectAtIndex:0];
            NSMutableDictionary *p = [NSMutableDictionary dictionaryWithObjectsAndKeys:iid, @"id", rev ?: @"", @"rev",
                [it objectForKey:@"name"] ?: @"", @"name", [it objectForKey:@"series"] ?: @"", @"series",
                [f0 objectForKey:@"name"] ?: @"book.cbz", @"file", [f0 objectForKey:@"size"] ?: [NSNumber numberWithInt:0], @"size", nil];
            [_pending addObject:p];
            _pendingBytes += [[p objectForKey:@"size"] unsignedLongLongValue];
        }
        _pendingCount = (NSInteger)[_pending count];
        _busyRefresh = NO; _errorText = nil;
        [self setStatus:MCStationConnected];
        if (_autoGo && _pendingCount > 0) { _autoGo = NO; [self downloadPending]; }
    }];
}

#pragma mark - загрузка

- (void)downloadPending {
    if (_downloading || ![_pending count] || !_host) return;
    _downloading = YES; _cancelled = NO; _doneCount = 0; _failedCount = 0; _totalCount = (NSInteger)[_pending count];
    _doneBytes = 0; _got = 0; _allBytes = _pendingBytes;
    [UIApplication sharedApplication].idleTimerDisabled = YES;
    _bg = [[UIApplication sharedApplication] beginBackgroundTaskWithExpirationHandler:^{ [self cancel]; }];
    [self changed];
    [self next];
}

- (void)next {
    if (_cancelled || ![_pending count]) { [self finishAll]; return; }
    _cur = [_pending objectAtIndex:0];
    _currentName = [_cur objectForKey:@"name"]; _currentProgress = 0; _got = 0;
    NSString *series = [_cur objectForKey:@"series"];
    NSString *dir = [series length] ? [[MCStore shared].booksDir stringByAppendingPathComponent:Safe(series)] : [MCStore shared].booksDir;
    [[NSFileManager defaultManager] createDirectoryAtPath:dir withIntermediateDirectories:YES attributes:nil error:nil];
    NSString *fn = Safe([_cur objectForKey:@"file"]);
    // тот же файл от другого тома не должен затереть чужую книгу
    NSMutableDictionary *sync = [self loadSync];
    NSString *dest = [dir stringByAppendingPathComponent:fn];
    NSString *myRel = [[sync objectForKey:[_cur objectForKey:@"id"]] objectForKey:@"rel"];
    NSString *destRel = [dest substringFromIndex:[[MCStore shared].docs length] + 1];
    if ([[NSFileManager defaultManager] fileExistsAtPath:dest] && ![destRel isEqualToString:myRel]) {
        dest = [dir stringByAppendingPathComponent:[NSString stringWithFormat:@"%@ (%@).%@", [fn stringByDeletingPathExtension], [[_cur objectForKey:@"id"] substringToIndex:4], [fn pathExtension]]];
    }
    _destPath = dest; _partPath = [dest stringByAppendingString:@".part"];
    unsigned long long have = [[[[NSFileManager defaultManager] attributesOfItemAtPath:_partPath error:nil] objectForKey:NSFileSize] unsignedLongLongValue];
    NSMutableURLRequest *r = [NSMutableURLRequest requestWithURL:[self urlForPath:[NSString stringWithFormat:@"/api/lib/file/%@/0", [_cur objectForKey:@"id"]]]
                                                     cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:40];
    unsigned long long size = [[_cur objectForKey:@"size"] unsignedLongLongValue];
    if (have > 0 && have < size) [r setValue:[NSString stringWithFormat:@"bytes=%llu-", have] forHTTPHeaderField:@"Range"];
    else have = 0;
    _got = have; _expect = size;
    if (have == 0) [[NSFileManager defaultManager] removeItemAtPath:_partPath error:nil];
    if (![[NSFileManager defaultManager] fileExistsAtPath:_partPath]) [[NSFileManager defaultManager] createFileAtPath:_partPath contents:nil attributes:nil];
    _fh = [NSFileHandle fileHandleForWritingAtPath:_partPath];
    [_fh seekToEndOfFile];
    _conn = [[NSURLConnection alloc] initWithRequest:r delegate:self startImmediately:NO];
    [_conn scheduleInRunLoop:[NSRunLoop mainRunLoop] forMode:NSRunLoopCommonModes];
    [_conn start];
    [self changed];
}

- (void)connection:(NSURLConnection *)c didReceiveResponse:(NSURLResponse *)resp {
    NSInteger code = [resp isKindOfClass:[NSHTTPURLResponse class]] ? [(NSHTTPURLResponse *)resp statusCode] : 0;
    if (code == 200 && _got > 0) { [_fh truncateFileAtOffset:0]; _got = 0; }     // сервер не понял Range — качаем заново
    if (code != 200 && code != 206) { [_conn cancel]; _conn = nil; [self itemFailed:[NSString stringWithFormat:@"Станция ответила кодом %ld", (long)code]]; }
}
- (void)connection:(NSURLConnection *)c didReceiveData:(NSData *)data {
    @try { [_fh writeData:data]; } @catch (NSException *e) { [_conn cancel]; _conn = nil; [self itemFailed:@"Не удалось записать файл (нет места?)"]; return; }
    _got += [data length];
    _currentProgress = _expect ? MIN(1.0f, (float)((double)_got / (double)_expect)) : 0;
    [self changed];
}
- (void)connection:(NSURLConnection *)c didFailWithError:(NSError *)error {
    _conn = nil; [_fh closeFile]; _fh = nil;
    if (_cancelled) return;
    [self itemFailed:[error localizedDescription]];
}
- (void)connectionDidFinishLoading:(NSURLConnection *)c {
    _conn = nil; [_fh closeFile]; _fh = nil;
    NSFileManager *fm = [NSFileManager defaultManager];
    [fm removeItemAtPath:_destPath error:nil];
    if (![fm moveItemAtPath:_partPath toPath:_destPath error:nil]) { [self itemFailed:@"Не удалось сохранить файл"]; return; }
    NSString *iid = [_cur objectForKey:@"id"], *rev = [_cur objectForKey:@"rev"];
    NSMutableDictionary *sync = [self loadSync];
    [sync setObject:[NSDictionary dictionaryWithObjectsAndKeys:rev, @"rev", [_destPath substringFromIndex:[[MCStore shared].docs length] + 1], @"rel", nil] forKey:iid];
    [sync writeToFile:[self syncPath] atomically:YES];
    NSURL *ack = [self urlForPath:[NSString stringWithFormat:@"/api/lib/ack?d=%@&id=%@&rev=%@", [self deviceId], iid,
                                   [rev stringByAddingPercentEscapesUsingEncoding:NSUTF8StringEncoding]]];
    [NSURLConnection sendAsynchronousRequest:[NSURLRequest requestWithURL:ack cachePolicy:NSURLRequestReloadIgnoringLocalCacheData timeoutInterval:8]
                                       queue:[NSOperationQueue mainQueue] completionHandler:^(NSURLResponse *r, NSData *d, NSError *e) {}];
    _doneBytes += [[_cur objectForKey:@"size"] unsignedLongLongValue]; _got = 0;
    _doneCount++;
    [_pending removeObject:_cur]; _pendingCount = (NSInteger)[_pending count];
    [[NSNotificationCenter defaultCenter] postNotificationName:MCLibraryChanged object:nil];
    [self next];
}

- (void)itemFailed:(NSString *)why {
    _failedCount++; _errorText = [NSString stringWithFormat:@"«%@»: %@", [_cur objectForKey:@"name"], why];
    _doneBytes += [[_cur objectForKey:@"size"] unsignedLongLongValue]; _got = 0;
    [_pending removeObject:_cur]; _pendingCount = (NSInteger)[_pending count];
    // обрыв связи: остальное тоже не пойдёт — останавливаемся, чтобы не гонять зря
    if ([why rangeOfString:@"подключ"].location != NSNotFound || [why rangeOfString:@"onnect"].location != NSNotFound || [why rangeOfString:@"timed out"].location != NSNotFound || [why rangeOfString:@"Истекло"].location != NSNotFound) { [self finishAll]; return; }
    [self next];
}

- (void)cancel {
    _cancelled = YES; [_conn cancel]; _conn = nil; [_fh closeFile]; _fh = nil;
    if (_downloading) [self finishAll];
}

- (void)finishAll {
    _downloading = NO; _currentName = nil; _currentProgress = 0;
    [UIApplication sharedApplication].idleTimerDisabled = NO;
    if (_bg != UIBackgroundTaskInvalid) { [[UIApplication sharedApplication] endBackgroundTask:_bg]; _bg = UIBackgroundTaskInvalid; }
    [self changed];
    if (_doneCount > 0) [[NSNotificationCenter defaultCenter] postNotificationName:MCLibraryChanged object:nil];
}

- (void)forgetDeleted {
    NSMutableDictionary *sync = [self loadSync];
    for (NSString *k in [sync allKeys]) {
        NSDictionary *e = [sync objectForKey:k];
        if ([[e objectForKey:@"deleted"] boolValue]) [sync removeObjectForKey:k];
    }
    [sync writeToFile:[self syncPath] atomically:YES];
    [self refresh];
}

@end

#pragma mark - экран «Станция»

@implementation MCStationController {
    UITextField *_addr;
}

- (id)init { return [super initWithStyle:UITableViewStyleGrouped]; }

- (void)viewDidLoad {
    [super viewDidLoad];
    self.title = @"Станция";
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(onChange) name:MCStationChanged object:nil];
}
- (void)dealloc { [[NSNotificationCenter defaultCenter] removeObserver:self]; }
- (void)viewWillAppear:(BOOL)animated {
    [super viewWillAppear:animated];
    if (![MCStation shared].downloading && [MCStation shared].status != MCStationSearching) [[MCStation shared] refresh];
}
- (void)onChange { [self.tableView reloadData]; }
- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }

- (NSInteger)numberOfSectionsInTableView:(UITableView *)t { return 3; }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s {
    MCStation *st = [MCStation shared];
    if (s == 0) return 2;
    if (s == 1) { if (st.downloading) return 3; return st.status == MCStationConnected ? (st.pendingCount > 0 ? 2 : 1) : 0; }
    return 2;
}
- (NSString *)tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s {
    return s == 0 ? @"Компьютер" : (s == 1 && ([MCStation shared].status == MCStationConnected || [MCStation shared].downloading) ? @"Книги" : (s == 2 ? @"Адрес вручную" : nil));
}
- (NSString *)tableView:(UITableView *)t titleForFooterInSection:(NSInteger)s {
    if (s == 0) return @"Станция — программа «Мое_станция» на компьютере. Добавьте в её вкладку «Библиотека» папки или перетащите файлы, а здесь нажмите «Скачать». iPad и компьютер должны быть в одной сети Wi-Fi.";
    if (s == 2) return @"Обычно не нужен: iPad находит компьютер сам. Впишите адрес, если станция в другой сети, например 192.168.0.10:8765.";
    return nil;
}

- (UITableViewCell *)cell:(UITableView *)t style:(UITableViewCellStyle)st id:(NSString *)i {
    UITableViewCell *c = [t dequeueReusableCellWithIdentifier:i];
    if (!c) { c = [[UITableViewCell alloc] initWithStyle:st reuseIdentifier:i]; }
    c.accessoryView = nil; c.accessoryType = UITableViewCellAccessoryNone; c.selectionStyle = UITableViewCellSelectionStyleBlue;
    c.textLabel.textAlignment = UITextAlignmentLeft; c.textLabel.textColor = [UIColor blackColor]; c.detailTextLabel.text = nil;
    return c;
}

- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    MCStation *st = [MCStation shared];
    UITableViewCell *c;
    if (ip.section == 0 && ip.row == 0) {
        c = [self cell:t style:UITableViewCellStyleSubtitle id:@"st"];
        c.selectionStyle = UITableViewCellSelectionStyleNone;
        if (st.status == MCStationSearching) {
            c.textLabel.text = @"Ищу станцию…"; c.detailTextLabel.text = @"Обычно это несколько секунд";
            UIActivityIndicatorView *a = [[UIActivityIndicatorView alloc] initWithActivityIndicatorStyle:UIActivityIndicatorViewStyleGray]; [a startAnimating]; c.accessoryView = a;
        } else if (st.status == MCStationConnected || st.downloading) {
            c.textLabel.text = [st.name length] ? st.name : @"Станция найдена";
            c.detailTextLabel.text = [NSString stringWithFormat:@"%@ · версия %@ · на станции книг: %ld", st.host, st.version, (long)st.totalOnStation];
        } else {
            c.textLabel.text = @"Станция не найдена"; c.detailTextLabel.text = st.errorText ?: @"Нажмите «Найти заново»";
            c.detailTextLabel.numberOfLines = 3;
        }
    } else if (ip.section == 0) {
        c = [self cell:t style:UITableViewCellStyleDefault id:@"btn"];
        c.textLabel.text = @"Найти заново"; c.textLabel.textAlignment = UITextAlignmentCenter; c.textLabel.textColor = [UIColor colorWithRed:0.22f green:0.33f blue:0.53f alpha:1];
    } else if (ip.section == 1) {
        if (st.downloading) {
            if (ip.row == 0) {
                c = [self cell:t style:UITableViewCellStyleSubtitle id:@"dl"];
                c.selectionStyle = UITableViewCellSelectionStyleNone;
                c.textLabel.text = [NSString stringWithFormat:@"Загружаю %ld из %ld", (long)MIN(st.doneCount + st.failedCount + 1, st.totalCount), (long)st.totalCount];
                c.detailTextLabel.text = st.currentName;
            } else if (ip.row == 1) {
                c = [self cell:t style:UITableViewCellStyleDefault id:@"pg"];
                c.selectionStyle = UITableViewCellSelectionStyleNone; c.textLabel.text = @" ";
                UIProgressView *p = [[UIProgressView alloc] initWithProgressViewStyle:UIProgressViewStyleDefault];
                p.frame = CGRectMake(15, 18, t.bounds.size.width - 70, 10); p.progress = st.overallProgress; p.autoresizingMask = UIViewAutoresizingFlexibleWidth;
                p.tag = 77; [[c.contentView viewWithTag:77] removeFromSuperview]; [c.contentView addSubview:p];
            } else {
                c = [self cell:t style:UITableViewCellStyleDefault id:@"btn"];
                c.textLabel.text = @"Остановить"; c.textLabel.textAlignment = UITextAlignmentCenter; c.textLabel.textColor = [UIColor redColor];
            }
        } else if (ip.row == 0) {
            c = [self cell:t style:UITableViewCellStyleSubtitle id:@"new"];
            c.selectionStyle = UITableViewCellSelectionStyleNone;
            if (st.pendingCount > 0) { c.textLabel.text = [NSString stringWithFormat:@"Новых книг: %ld", (long)st.pendingCount]; c.detailTextLabel.text = Bytes(st.pendingBytes); }
            else { c.textLabel.text = @"Всё скачано"; c.detailTextLabel.text = st.errorText ?: @"Новых книг на станции нет"; c.detailTextLabel.numberOfLines = 3; }
        } else {
            c = [self cell:t style:UITableViewCellStyleDefault id:@"btn"];
            c.textLabel.text = @"Скачать"; c.textLabel.textAlignment = UITextAlignmentCenter; c.textLabel.textColor = [UIColor colorWithRed:0.22f green:0.33f blue:0.53f alpha:1];
        }
    } else if (ip.row == 0) {
        c = [self cell:t style:UITableViewCellStyleDefault id:@"addr"];
        c.selectionStyle = UITableViewCellSelectionStyleNone; c.textLabel.text = @"";
        if (!_addr) {
            _addr = [[UITextField alloc] initWithFrame:CGRectMake(15, 11, 360, 24)];
            _addr.placeholder = @"192.168.0.10:8765"; _addr.keyboardType = UIKeyboardTypeURL; _addr.autocorrectionType = UITextAutocorrectionTypeNo;
            _addr.autocapitalizationType = UITextAutocapitalizationTypeNone; _addr.clearButtonMode = UITextFieldViewModeWhileEditing;
            _addr.returnKeyType = UIReturnKeyDone; _addr.delegate = self; _addr.font = [UIFont systemFontOfSize:17];
            _addr.autoresizingMask = UIViewAutoresizingFlexibleWidth;
            _addr.text = [MCStore shared].stationAddress;
        }
        _addr.frame = CGRectMake(15, 11, t.bounds.size.width - 70, 24);
        [_addr removeFromSuperview]; [c.contentView addSubview:_addr];
    } else {
        c = [self cell:t style:UITableViewCellStyleDefault id:@"btn"];
        c.textLabel.text = @"Прислать удалённое снова"; c.textLabel.textAlignment = UITextAlignmentCenter; c.textLabel.textColor = [UIColor colorWithRed:0.22f green:0.33f blue:0.53f alpha:1];
    }
    return c;
}

- (BOOL)textFieldShouldReturn:(UITextField *)f { [f resignFirstResponder]; return YES; }
- (void)textFieldDidEndEditing:(UITextField *)f {
    [MCStore shared].stationAddress = [f.text stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceCharacterSet]];
    [[MCStation shared] refresh];
}

- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    [t deselectRowAtIndexPath:ip animated:YES];
    MCStation *st = [MCStation shared];
    if (ip.section == 0 && ip.row == 1) [st refresh];
    else if (ip.section == 1) {
        if (st.downloading && ip.row == 2) [st cancel];
        else if (!st.downloading && ip.row == 1) [st downloadPending];
    } else if (ip.section == 2 && ip.row == 1) [st forgetDeleted];
}

@end
