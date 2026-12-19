#import "MRWifi.h"
#import "MRCatalog.h"
#import "MRLibrary.h"
#import <sys/socket.h>
#import <netinet/in.h>
#import <arpa/inet.h>
#import <ifaddrs.h>
#import <unistd.h>

#define WIFI_PORT 8080

@implementation MRWifiServer {
    int _sock;
    BOOL _running;
}
@synthesize running = _running;

+ (MRWifiServer *)shared { static MRWifiServer *s; if (!s) s = [[MRWifiServer alloc] init]; return s; }

- (NSString *)address {
    struct ifaddrs *ifa = NULL, *p;
    NSString *res = nil;
    if (getifaddrs(&ifa) != 0) return nil;
    for (p = ifa; p; p = p->ifa_next) {
        if (!p->ifa_addr || p->ifa_addr->sa_family != AF_INET) continue;
        if (strncmp(p->ifa_name, "en", 2) != 0) continue;           // Wi-Fi
        char buf[32];
        inet_ntop(AF_INET, &((struct sockaddr_in *)p->ifa_addr)->sin_addr, buf, sizeof buf);
        res = [NSString stringWithFormat:@"http://%s:%d", buf, WIFI_PORT];
        break;
    }
    freeifaddrs(ifa);
    return res;
}

- (BOOL)start {
    if (_running) return YES;
    int s = socket(AF_INET, SOCK_STREAM, 0);
    if (s < 0) return NO;
    int on = 1;
    setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &on, sizeof on);
    struct sockaddr_in a;
    memset(&a, 0, sizeof a);
    a.sin_len = sizeof a; a.sin_family = AF_INET; a.sin_port = htons(WIFI_PORT); a.sin_addr.s_addr = htonl(INADDR_ANY);
    if (bind(s, (struct sockaddr *)&a, sizeof a) != 0 || listen(s, 8) != 0) { close(s); return NO; }
    _sock = s; _running = YES;
    dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_DEFAULT, 0), ^{
        while (self->_running) {
            int c = accept(s, NULL, NULL);
            if (c < 0) { if (!self->_running) break; continue; }
            int one = 1;
            setsockopt(c, SOL_SOCKET, SO_NOSIGPIPE, &one, sizeof one);
            dispatch_async(dispatch_get_global_queue(DISPATCH_QUEUE_PRIORITY_DEFAULT, 0), ^{ [self handle:c]; });
        }
    });
    return YES;
}

- (void)stop {
    if (!_running) return;
    _running = NO;
    shutdown(_sock, SHUT_RDWR);
    close(_sock);
    _sock = -1;
}

// ---- вспомогательное ----
static void sendAll(int fd, const void *d, size_t n) {
    const char *p = (const char *)d;
    while (n > 0) { ssize_t w = send(fd, p, n, 0); if (w <= 0) return; p += w; n -= w; }
}
static void sendResp(int fd, int code, NSString *type, NSData *body) {
    NSString *h = [NSString stringWithFormat:@"HTTP/1.1 %d %@\r\nContent-Type: %@\r\nContent-Length: %d\r\nConnection: close\r\nCache-Control: no-store\r\n\r\n",
                   code, code == 200 ? @"OK" : @"Error", type, (int)[body length]];
    NSData *hd = [h dataUsingEncoding:NSUTF8StringEncoding];
    sendAll(fd, [hd bytes], [hd length]);
    if (body) sendAll(fd, [body bytes], [body length]);
}
static NSString *queryValue(NSString *q, NSString *key) {
    for (NSString *pair in [q componentsSeparatedByString:@"&"]) {
        NSRange r = [pair rangeOfString:@"="];
        if (r.location == NSNotFound) continue;
        if ([[pair substringToIndex:r.location] isEqualToString:key]) {
            NSString *v = [[pair substringFromIndex:r.location + 1] stringByReplacingOccurrencesOfString:@"+" withString:@" "];
            return [v stringByReplacingPercentEscapesUsingEncoding:NSUTF8StringEncoding];
        }
    }
    return nil;
}

- (NSString *)folderFor:(NSString *)dir {
    if ([dir isEqualToString:@"system"]) return [MRCatalog systemDir];
    if ([dir isEqualToString:@"cores"]) return [[MRCatalog documents] stringByAppendingPathComponent:@"cores"];
    for (NSDictionary *c in [MRCatalog consoles])
        if ([[c objectForKey:@"folder"] isEqualToString:dir]) return [[MRCatalog romsDir] stringByAppendingPathComponent:dir];
    return nil;
}

- (NSString *)page {
    NSMutableString *opts = [NSMutableString string];
    for (NSDictionary *c in [MRCatalog consoles])
        [opts appendFormat:@"<option value=\"%@\">%@</option>", [c objectForKey:@"folder"], [c objectForKey:@"name"]];
    [opts appendString:@"<option value=\"system\">BIOS (папка system)</option><option value=\"cores\">Ядра (папка cores)</option>"];
    return [NSString stringWithFormat:
    @"<!DOCTYPE html><html><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>Мое_ретро</title>"
    @"<style>body{font-family:-apple-system,Segoe UI,Arial,sans-serif;max-width:720px;margin:30px auto;padding:0 16px;color:#222}"
    @"h1{margin:0 0 6px}select,button{font-size:17px;padding:8px}#drop{border:3px dashed #8896ad;border-radius:14px;padding:46px 10px;text-align:center;margin:18px 0;color:#556;background:#f2f5fa}"
    @"#drop.on{background:#dbe8ff;border-color:#3a78e0}.f{margin:6px 0;padding:8px 10px;background:#f4f4f4;border-radius:6px}"
    @".bar{height:8px;background:#ddd;border-radius:4px;margin-top:5px}.bar i{display:block;height:8px;background:#3a78e0;border-radius:4px;width:0}.ok{color:#1b8a3a}.bad{color:#c22}</style></head><body>"
    @"<h1>Мое_ретро</h1><p>Загрузка игр на iPad. Выберите консоль, перетащите файлы в рамку и дождитесь зелёных галочек.</p>"
    @"<p>Консоль: <select id=\"dir\">%@</select></p>"
    @"<div id=\"drop\">Перетащите файлы сюда<br>или <button onclick=\"document.getElementById('pick').click()\">выберите файлы</button><input id=\"pick\" type=\"file\" multiple style=\"display:none\"></div>"
    @"<div id=\"log\"></div>"
    @"<script>"
    @"var q=[],busy=false,log=document.getElementById('log'),drop=document.getElementById('drop');"
    @"function add(fs){for(var i=0;i<fs.length;i++){var d=document.createElement('div');d.className='f';d.innerHTML='<b></b> <span></span><div class=bar><i></i></div>';"
    @"d.firstChild.textContent=fs[i].name;log.appendChild(d);q.push({f:fs[i],el:d,dir:document.getElementById('dir').value});}go();}"
    @"function go(){if(busy||!q.length)return;busy=true;var t=q.shift(),x=new XMLHttpRequest(),sp=t.el.getElementsByTagName('span')[0],bar=t.el.getElementsByTagName('i')[0];"
    @"x.open('POST','/upload?dir='+encodeURIComponent(t.dir)+'&name='+encodeURIComponent(t.f.name));"
    @"x.upload.onprogress=function(e){if(e.lengthComputable){var p=Math.round(e.loaded*100/e.total);bar.style.width=p+'%%';sp.textContent=p+'%%';}};"
    @"x.onload=function(){if(x.status==200){sp.textContent='готово ✓';sp.className='ok';bar.style.width='100%%';}else{sp.textContent='ошибка: '+x.responseText;sp.className='bad';}busy=false;go();};"
    @"x.onerror=function(){sp.textContent='обрыв связи';sp.className='bad';busy=false;go();};x.send(t.f);}"
    @"drop.ondragover=function(e){e.preventDefault();drop.className='on';};drop.ondragleave=function(){drop.className='';};"
    @"drop.ondrop=function(e){e.preventDefault();drop.className='';add(e.dataTransfer.files);};"
    @"document.getElementById('pick').onchange=function(){add(this.files);this.value='';};"
    @"</script></body></html>", opts];
}

- (void)handle:(int)fd {
    @autoreleasepool {
        NSMutableData *buf = [NSMutableData data];
        char tmp[8192];
        NSRange hend = NSMakeRange(NSNotFound, 0);
        NSData *sep = [@"\r\n\r\n" dataUsingEncoding:NSASCIIStringEncoding];
        while (hend.location == NSNotFound && [buf length] < 32768) {
            ssize_t n = recv(fd, tmp, sizeof tmp, 0);
            if (n <= 0) { close(fd); return; }
            [buf appendBytes:tmp length:n];
            hend = [buf rangeOfData:sep options:0 range:NSMakeRange(0, [buf length])];
        }
        if (hend.location == NSNotFound) { close(fd); return; }
        NSString *head = [[NSString alloc] initWithData:[buf subdataWithRange:NSMakeRange(0, hend.location)] encoding:NSUTF8StringEncoding];
        NSArray *lines = [head componentsSeparatedByString:@"\r\n"];
        NSArray *rl = [[lines objectAtIndex:0] componentsSeparatedByString:@" "];
        if (rl.count < 2) { close(fd); return; }
        NSString *method = [rl objectAtIndex:0], *target = [rl objectAtIndex:1];
        long long clen = 0;
        for (NSString *l in lines) if ([[l lowercaseString] hasPrefix:@"content-length:"]) clen = [[[l substringFromIndex:15] stringByTrimmingCharactersInSet:[NSCharacterSet whitespaceCharacterSet]] longLongValue];
        NSString *path = target, *query = @"";
        NSRange qr = [target rangeOfString:@"?"];
        if (qr.location != NSNotFound) { path = [target substringToIndex:qr.location]; query = [target substringFromIndex:qr.location + 1]; }

        if ([method isEqualToString:@"GET"] && [path isEqualToString:@"/"]) {
            sendResp(fd, 200, @"text/html; charset=utf-8", [[self page] dataUsingEncoding:NSUTF8StringEncoding]);
        } else if ([method isEqualToString:@"POST"] && [path isEqualToString:@"/upload"]) {
            NSString *folder = [self folderFor:queryValue(query, @"dir")];
            NSString *name = [queryValue(query, @"name") lastPathComponent];
            if (!folder || !name.length || [name hasPrefix:@"."]) {
                sendResp(fd, 400, @"text/plain; charset=utf-8", [@"Неверная папка или имя файла" dataUsingEncoding:NSUTF8StringEncoding]);
            } else {
                [[NSFileManager defaultManager] createDirectoryAtPath:folder withIntermediateDirectories:YES attributes:nil error:nil];
                NSString *dest = [folder stringByAppendingPathComponent:name];
                NSString *part = [dest stringByAppendingString:@".part"];
                FILE *f = fopen([part fileSystemRepresentation], "wb");
                BOOL ok = (f != NULL);
                long long got = 0;
                NSUInteger bodyStart = hend.location + hend.length;
                if (ok && [buf length] > bodyStart) {
                    NSUInteger have = [buf length] - bodyStart;
                    if (have > (NSUInteger)clen) have = (NSUInteger)clen;
                    ok = fwrite((const char *)[buf bytes] + bodyStart, 1, have, f) == have;
                    got = have;
                }
                static char big[65536];
                char *chunk = (char *)malloc(65536); (void)big;
                while (ok && got < clen) {
                    long long want = clen - got; if (want > 65536) want = 65536;
                    ssize_t n = recv(fd, chunk, (size_t)want, 0);
                    if (n <= 0) { ok = NO; break; }
                    if (fwrite(chunk, 1, n, f) != (size_t)n) { ok = NO; break; }
                    got += n;
                }
                free(chunk);
                if (f) fclose(f);
                if (ok) {
                    [[NSFileManager defaultManager] removeItemAtPath:dest error:nil];
                    ok = [[NSFileManager defaultManager] moveItemAtPath:part toPath:dest error:nil];
                } else [[NSFileManager defaultManager] removeItemAtPath:part error:nil];
                if (ok) [MRLibrary invalidate];
                sendResp(fd, ok ? 200 : 500, @"text/plain; charset=utf-8", [(ok ? @"ok" : @"Не удалось записать файл (нет места?)") dataUsingEncoding:NSUTF8StringEncoding]);
            }
        } else {
            sendResp(fd, 404, @"text/plain; charset=utf-8", [@"Нет такой страницы" dataUsingEncoding:NSUTF8StringEncoding]);
        }
        close(fd);
    }
}
@end

// ---- экран «Загрузка по Wi-Fi» ----
@implementation MRWifiController {
    UILabel *_addr, *_info;
    UISwitch *_sw;
}
- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }
- (void)loadView {
    UIView *v = [[UIView alloc] initWithFrame:[[UIScreen mainScreen] bounds]];
    v.backgroundColor = [UIColor groupTableViewBackgroundColor];
    self.view = v;
    self.title = @"Загрузка по Wi-Fi";
    UILabel *t = [[UILabel alloc] initWithFrame:CGRectMake(30, 30, 320, 30)];
    t.text = @"Включить загрузку"; t.font = [UIFont boldSystemFontOfSize:19]; t.backgroundColor = [UIColor clearColor];
    [v addSubview:t];
    _sw = [[UISwitch alloc] initWithFrame:CGRectMake(300, 28, 80, 30)];
    [_sw addTarget:self action:@selector(toggle) forControlEvents:UIControlEventValueChanged];
    [v addSubview:_sw];
    _addr = [[UILabel alloc] initWithFrame:CGRectMake(20, 90, 600, 44)];
    _addr.font = [UIFont fontWithName:@"Courier-Bold" size:26]; _addr.textColor = [UIColor colorWithRed:0.1f green:0.3f blue:0.7f alpha:1];
    _addr.backgroundColor = [UIColor clearColor]; _addr.adjustsFontSizeToFitWidth = YES;
    [v addSubview:_addr];
    _info = [[UILabel alloc] initWithFrame:CGRectMake(20, 150, 640, 300)];
    _info.numberOfLines = 0; _info.font = [UIFont systemFontOfSize:17]; _info.backgroundColor = [UIColor clearColor];
    _info.textColor = [UIColor darkGrayColor];
    [v addSubview:_info];
    [self refresh];
}
- (void)refresh {
    BOOL on = [MRWifiServer shared].running;
    _sw.on = on;
    NSString *a = [[MRWifiServer shared] address];
    if (on && a) {
        _addr.text = a;
        _info.text = @"1. Компьютер и iPad должны быть в одной сети Wi-Fi.\n2. На компьютере откройте в браузере этот адрес.\n3. Выберите консоль и перетащите файлы игр в рамку. Для PlayStation загружайте .cue вместе с .bin.\n4. Дождитесь зелёных галочек и вернитесь в «Библиотеку».\n\nЗагрузка работает, пока открыт этот экран. Не блокируйте iPad во время передачи.";
    } else if (on) {
        _addr.text = @"Нет Wi-Fi";
        _info.text = @"iPad не подключён к Wi-Fi: адрес получить нельзя.";
    } else {
        _addr.text = @"";
        _info.text = @"Включите переключатель — программа покажет адрес, который нужно открыть на компьютере.";
    }
}
- (void)toggle {
    if (_sw.on) { if (![[MRWifiServer shared] start]) { UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Не вышло" message:@"Не удалось запустить сервер (порт 8080 занят?)" delegate:nil cancelButtonTitle:@"OK" otherButtonTitles:nil]; [a show]; } }
    else [[MRWifiServer shared] stop];
    [[UIApplication sharedApplication] setIdleTimerDisabled:_sw.on];
    [self refresh];
}
- (void)viewWillDisappear:(BOOL)a {
    [super viewWillDisappear:a];
    [[MRWifiServer shared] stop];
    [[UIApplication sharedApplication] setIdleTimerDisabled:NO];
}
@end
