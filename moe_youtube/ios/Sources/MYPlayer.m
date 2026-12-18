#import "MYPlayer.h"
#import "MYApi.h"
#import "MYStore.h"
#import <UIKit/UIKit.h>
#import <MediaPlayer/MediaPlayer.h>

@implementation MYPlayer {
    UIView *_overlay;
    UILabel *_overlayLabel;
    NSInteger _token;
    NSDictionary *_item;
    BOOL _audio;
    MPMoviePlayerController *_mp;
    UIViewController *_presenter;
    NSTimer *_posTimer;
    BOOL _speedApplied;
    BOOL _resumeAllowed;
}

+ (MYPlayer *)shared {
    static MYPlayer *p = nil;
    if (!p) p = [[MYPlayer alloc] init];
    return p;
}

- (UIWindow *)window { return [UIApplication sharedApplication].keyWindow; }

- (void)alertText:(NSString *)t {
    UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Мое_ютуб" message:t delegate:nil
                                      cancelButtonTitle:@"OK" otherButtonTitles:nil];
    [a show];
}

// ---------------------------------------------------------------- окошко ожидания

- (void)showOverlay {
    if (_overlay) return;
    UIWindow *w = [self window];
    _overlay = [[UIView alloc] initWithFrame:w.bounds];
    _overlay.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
    _overlay.backgroundColor = [UIColor colorWithWhite:0 alpha:0.85];

    UIView *box = [[UIView alloc] initWithFrame:CGRectMake(0, 0, 420, 190)];
    box.center = CGPointMake(_overlay.bounds.size.width / 2, _overlay.bounds.size.height / 3);
    box.autoresizingMask = UIViewAutoresizingFlexibleLeftMargin | UIViewAutoresizingFlexibleRightMargin |
                           UIViewAutoresizingFlexibleTopMargin | UIViewAutoresizingFlexibleBottomMargin;
    box.backgroundColor = [UIColor colorWithWhite:0.15 alpha:1];
    box.layer.cornerRadius = 12;

    UIActivityIndicatorView *sp = [[UIActivityIndicatorView alloc] initWithActivityIndicatorStyle:UIActivityIndicatorViewStyleWhiteLarge];
    sp.center = CGPointMake(210, 40);
    [sp startAnimating];
    [box addSubview:sp];

    _overlayLabel = [[UILabel alloc] initWithFrame:CGRectMake(20, 70, 380, 60)];
    _overlayLabel.backgroundColor = [UIColor clearColor];
    _overlayLabel.textColor = [UIColor whiteColor];
    _overlayLabel.textAlignment = UITextAlignmentCenter;
    _overlayLabel.numberOfLines = 3;
    _overlayLabel.font = [UIFont systemFontOfSize:17];
    [box addSubview:_overlayLabel];

    UIButton *cancel = [UIButton buttonWithType:UIButtonTypeRoundedRect];
    cancel.frame = CGRectMake(150, 138, 120, 38);
    [cancel setTitle:@"Отмена" forState:UIControlStateNormal];
    [cancel addTarget:self action:@selector(cancelPlayback) forControlEvents:UIControlEventTouchUpInside];
    [box addSubview:cancel];

    [_overlay addSubview:box];
    [w addSubview:_overlay];
}

- (void)hideOverlay {
    [_overlay removeFromSuperview];
    _overlay = nil;
    _overlayLabel = nil;
}

- (void)cancelPlayback {
    _token++;
    [self hideOverlay];
}

// ---------------------------------------------------------------- через сервер

- (void)playItem:(NSDictionary *)item audioOnly:(BOOL)audio {
    NSString *vid = [item objectForKey:@"id"];
    if (![vid isKindOfClass:[NSString class]] || [vid length] != 11) return;
    [MYStore rememberItem:item];
    _token++;
    _item = item;
    _audio = audio;
    [self showOverlay];
    _overlayLabel.text = audio ? @"Готовлю звук…" : @"Готовлю видео…";
    [self poll:[NSNumber numberWithInteger:_token]];
}

- (void)poll:(NSNumber *)tok {
    if ([tok integerValue] != _token) return;
    NSString *path = [NSString stringWithFormat:@"/api/status?id=%@&q=%d", [_item objectForKey:@"id"],
                      _audio ? 0 : (int)[MYApi quality]];
    [MYApi getPath:path timeout:20 completion:^(NSDictionary *j, NSString *err) {
        if ([tok integerValue] != _token) return;
        if (err) {
            _token++;
            [self hideOverlay];
            [self alertText:err];
            return;
        }
        NSString *state = [j objectForKey:@"state"];
        if ([state isEqualToString:@"ready"]) {
            _token++;
            [self hideOverlay];
            NSURL *url = [MYApi URLForPath:[j objectForKey:@"url"]];
            if (!url) { [self alertText:@"Сервер не вернул адрес видео."]; return; }
            id comp = [j objectForKey:@"complete"];
            BOOL complete = ![comp isKindOfClass:[NSNumber class]] || [comp boolValue];
            [self startPlayerWithURL:url resumeAllowed:complete];
            return;
        }
        if ([state isEqualToString:@"error"]) {
            _token++;
            [self hideOverlay];
            NSString *e = [j objectForKey:@"error"];
            [self alertText:([e length] ? e : @"Не получилось подготовить видео.")];
            return;
        }
        NSString *t;
        int pct = [[j objectForKey:@"percent"] intValue];
        if ([state isEqualToString:@"downloading"]) {
            t = [NSString stringWithFormat:@"Загружаю на сервер: %d%%", pct];
        } else if ([state isEqualToString:@"streaming"]) {
            t = [NSString stringWithFormat:@"Запускаю поток: %d%%", pct];
        } else if ([state isEqualToString:@"processing"]) {
            t = @"Обрабатываю…";
        } else if ([state isEqualToString:@"transcoding"]) {
            t = @"Подгоняю видео под iPad (это долго)…";
        } else {
            t = @"Жду очереди…";
        }
        _overlayLabel.text = t;
        [self performSelector:@selector(poll:) withObject:tok afterDelay:1.0];
    }];
}

// ---------------------------------------------------------------- из файла на iPad

- (void)playLocalPath:(NSString *)path item:(NSDictionary *)item {
    if (![[NSFileManager defaultManager] fileExistsAtPath:path]) {
        [self alertText:@"Файл не найден. Удалите запись и скачайте заново."];
        return;
    }
    [MYStore rememberItem:item];
    _item = item;
    _audio = [path hasSuffix:@".m4a"];
    [self startPlayerWithURL:[NSURL fileURLWithPath:path] resumeAllowed:YES];
}

// ---------------------------------------------------------------- плеер

- (void)startPlayerWithURL:(NSURL *)url resumeAllowed:(BOOL)resume {
    [self stopObserving];
    MPMoviePlayerViewController *vc = [[MPMoviePlayerViewController alloc] initWithContentURL:url];
    _mp = vc.moviePlayer;
    _mp.shouldAutoplay = YES;
    _speedApplied = NO;
    _resumeAllowed = resume;
    NSString *vid = [_item objectForKey:@"id"];
    double pos = resume ? [MYStore positionForId:vid] : 0;
    if (pos > 5) _mp.initialPlaybackTime = pos;

    NSNotificationCenter *nc = [NSNotificationCenter defaultCenter];
    [nc addObserver:self selector:@selector(playbackFinished:) name:MPMoviePlayerPlaybackDidFinishNotification object:_mp];
    [nc addObserver:self selector:@selector(loadStateChanged:) name:MPMoviePlayerLoadStateDidChangeNotification object:_mp];

    _posTimer = [NSTimer scheduledTimerWithTimeInterval:5.0 target:self selector:@selector(savePosition) userInfo:nil repeats:YES];
    NSInteger sleepMin = [MYStore sleepMinutes];
    if (sleepMin > 0) [self performSelector:@selector(sleepFired) withObject:nil afterDelay:sleepMin * 60.0];

    _presenter = [self window].rootViewController;
    [_presenter presentMoviePlayerViewControllerAnimated:vc];
}

- (void)loadStateChanged:(NSNotification *)n {
    if (_speedApplied || !_mp) return;
    if (_mp.loadState & MPMovieLoadStatePlaythroughOK) {
        _speedApplied = YES;
        float sp = [MYStore speed];
        if (sp > 1.01f || sp < 0.99f) _mp.currentPlaybackRate = sp;
    }
}

- (void)savePosition {
    if (!_mp) return;
    NSString *vid = [_item objectForKey:@"id"];
    double pos = _mp.currentPlaybackTime, dur = _mp.duration;
    if (isnan(pos) || isinf(pos) || pos < 1) return;
    if (isnan(dur) || isinf(dur)) dur = 0;
    if (!_resumeAllowed && dur <= 0) return;
    if (dur > 30 && pos > dur - 20) [MYStore clearPositionForId:vid];
    else [MYStore savePosition:pos duration:dur forId:vid];
}

- (void)sleepFired {
    if (!_mp) return;
    [_mp pause];
    [self savePosition];
    [_presenter dismissMoviePlayerViewControllerAnimated];
}

- (void)playbackFinished:(NSNotification *)n {
    NSNumber *reason = [[n userInfo] objectForKey:MPMoviePlayerPlaybackDidFinishReasonUserInfoKey];
    if (reason && [reason intValue] == MPMovieFinishReasonPlaybackEnded) {
        [MYStore clearPositionForId:[_item objectForKey:@"id"]];
    } else {
        [self savePosition];
    }
    [self stopObserving];
}

- (void)stopObserving {
    [NSObject cancelPreviousPerformRequestsWithTarget:self selector:@selector(sleepFired) object:nil];
    [_posTimer invalidate];
    _posTimer = nil;
    if (_mp) [[NSNotificationCenter defaultCenter] removeObserver:self];
    _mp = nil;
}

@end
