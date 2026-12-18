#import "MYSettingsController.h"
#import "MYApi.h"
#import "MYStore.h"
#import "MYDiscovery.h"
#import "MYDownloads.h"

@implementation MYSettingsController {
    UIScrollView *_scroll;
    UITextField *_addr;
    UISegmentedControl *_quality, *_speed, *_sleep;
    UILabel *_result, *_cacheLabel, *_dlLabel;
}

+ (NSString *)whatsNewText {
    return @"Версия " MY_APP_VERSION @"\n\n"
           @"• Вкладка «Подписки»: новые видео любимых каналов, число новых — на значке приложения (пока приложение открыто)\n"
           @"• Страница канала с кнопкой «Подписаться»\n"
           @"• Скачивание видео и звука прямо на iPad (вкладка «Скачанные»)\n"
           @"• Список «Смотреть позже»\n"
           @"• Продолжение с места, где остановились\n"
           @"• Режим «только звук» — играет при выключенном экране\n"
           @"• Вставка ссылки YouTube в строку поиска\n"
           @"• Автопоиск сервера в сети\n"
           @"• Скорость воспроизведения и таймер сна\n"
           @"• Управление кэшем";
}

- (id)initWithNibName:(NSString *)n bundle:(NSBundle *)b {
    self = [super initWithNibName:n bundle:b];
    if (self) self.title = @"Настройки";
    return self;
}

- (UILabel *)labelWithText:(NSString *)t y:(CGFloat)y h:(CGFloat)h size:(CGFloat)sz {
    UILabel *l = [[UILabel alloc] initWithFrame:CGRectMake(20, y, _scroll.bounds.size.width - 40, h)];
    l.text = t;
    l.font = [UIFont systemFontOfSize:sz];
    l.textColor = [UIColor whiteColor];
    l.backgroundColor = [UIColor clearColor];
    l.numberOfLines = 0;
    l.autoresizingMask = UIViewAutoresizingFlexibleWidth;
    [_scroll addSubview:l];
    return l;
}

- (UIButton *)buttonWithTitle:(NSString *)t frame:(CGRect)f action:(SEL)a {
    UIButton *b = [UIButton buttonWithType:UIButtonTypeRoundedRect];
    b.frame = f;
    [b setTitle:t forState:UIControlStateNormal];
    [b addTarget:self action:a forControlEvents:UIControlEventTouchUpInside];
    [_scroll addSubview:b];
    return b;
}

- (UISegmentedControl *)segWithItems:(NSArray *)items y:(CGFloat)y w:(CGFloat)w action:(SEL)a {
    UISegmentedControl *s = [[UISegmentedControl alloc] initWithItems:items];
    s.frame = CGRectMake(20, y, w, 38);
    [s addTarget:self action:a forControlEvents:UIControlEventValueChanged];
    [_scroll addSubview:s];
    return s;
}

- (void)loadView {
    _scroll = [[UIScrollView alloc] initWithFrame:[[UIScreen mainScreen] applicationFrame]];
    _scroll.backgroundColor = [UIColor blackColor];
    _scroll.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
    _scroll.contentSize = CGSizeMake(_scroll.bounds.size.width, 900);
    _scroll.alwaysBounceVertical = YES;
    self.view = _scroll;

    [self labelWithText:@"Адрес сервера (ПК или телефон, где запущено «Мое_ютуб сервер»):" y:16 h:44 size:15];
    _addr = [[UITextField alloc] initWithFrame:CGRectMake(20, 64, _scroll.bounds.size.width - 40, 38)];
    _addr.borderStyle = UITextBorderStyleRoundedRect;
    _addr.placeholder = @"например 192.168.1.5:8765";
    _addr.font = [UIFont systemFontOfSize:18];
    _addr.keyboardType = UIKeyboardTypeURL;
    _addr.autocorrectionType = UITextAutocorrectionTypeNo;
    _addr.autocapitalizationType = UITextAutocapitalizationTypeNone;
    _addr.clearButtonMode = UITextFieldViewModeWhileEditing;
    _addr.returnKeyType = UIReturnKeyDone;
    _addr.delegate = self;
    _addr.autoresizingMask = UIViewAutoresizingFlexibleWidth;
    _addr.text = [MYApi serverAddress];
    [_scroll addSubview:_addr];

    [self buttonWithTitle:@"Найти ПК автоматически" frame:CGRectMake(20, 112, 260, 44) action:@selector(findServer)];
    [self buttonWithTitle:@"Проверить связь" frame:CGRectMake(296, 112, 200, 44) action:@selector(testConnection)];
    _result = [self labelWithText:@"" y:164 h:96 size:15];

    [self labelWithText:@"Качество видео:" y:270 h:22 size:15];
    _quality = [self segWithItems:[NSArray arrayWithObjects:@"360p", @"480p", @"720p", nil] y:296 w:300 action:@selector(valuesChanged)];
    NSInteger q = [MYApi quality];
    _quality.selectedSegmentIndex = (q == 360) ? 0 : (q == 480 ? 1 : 2);

    [self labelWithText:@"Скорость воспроизведения (на iPad 1 может не работать):" y:346 h:22 size:15];
    _speed = [self segWithItems:[NSArray arrayWithObjects:@"0.75×", @"1×", @"1.25×", @"1.5×", nil] y:372 w:380 action:@selector(valuesChanged)];
    float sp = [MYStore speed];
    _speed.selectedSegmentIndex = (sp < 0.9f) ? 0 : (sp < 1.1f ? 1 : (sp < 1.4f ? 2 : 3));

    [self labelWithText:@"Таймер сна (видео само остановится):" y:422 h:22 size:15];
    _sleep = [self segWithItems:[NSArray arrayWithObjects:@"Выкл", @"15 мин", @"30 мин", @"60 мин", @"90 мин", nil] y:448 w:480 action:@selector(valuesChanged)];
    NSInteger sm = [MYStore sleepMinutes];
    _sleep.selectedSegmentIndex = (sm == 15) ? 1 : (sm == 30 ? 2 : (sm == 60 ? 3 : (sm == 90 ? 4 : 0)));

    [self labelWithText:@"Память" y:508 h:22 size:17];
    _cacheLabel = [self labelWithText:@"Кэш на ПК: …" y:536 h:24 size:15];
    [self buttonWithTitle:@"Очистить кэш на ПК" frame:CGRectMake(20, 566, 240, 44) action:@selector(askClearCache)];
    _dlLabel = [self labelWithText:@"" y:620 h:44 size:15];

    UILabel *hint = [self labelWithText:
        @"Подсказка: на ПК запустите «Мое_ютуб сервер» — в его окне будет написан адрес вида http://192.168.1.5:8765. "
        @"Обычно достаточно нажать «Найти ПК автоматически». iPad и ПК должны быть в одной сети Wi-Fi."
        y:672 h:70 size:13];
    hint.textColor = [UIColor lightGrayColor];

    [self buttonWithTitle:@"Что нового" frame:CGRectMake(20, 750, 160, 40) action:@selector(showWhatsNew)];
    UILabel *ver = [self labelWithText:[NSString stringWithFormat:@"Мое_ютуб %@", MY_APP_VERSION] y:800 h:20 size:12];
    ver.textColor = [UIColor grayColor];
}

- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }

- (void)viewWillAppear:(BOOL)animated {
    [super viewWillAppear:animated];
    _addr.text = [MYApi serverAddress];
    [self refreshMemory];
}

- (void)viewWillDisappear:(BOOL)animated {
    [self save];
    [super viewWillDisappear:animated];
}

- (void)save {
    [MYApi setServerAddress:_addr.text];
    NSInteger i = _quality.selectedSegmentIndex;
    [MYApi setQuality:(i == 0) ? 360 : (i == 1 ? 480 : 720)];
    float speeds[4] = {0.75f, 1.0f, 1.25f, 1.5f};
    [MYStore setSpeed:speeds[MAX(0, MIN(3, _speed.selectedSegmentIndex))]];
    NSInteger mins[5] = {0, 15, 30, 60, 90};
    [MYStore setSleepMinutes:mins[MAX(0, MIN(4, _sleep.selectedSegmentIndex))]];
}

- (void)valuesChanged { [self save]; }

- (BOOL)textFieldShouldReturn:(UITextField *)tf {
    [tf resignFirstResponder];
    [self save];
    return YES;
}

// ---------------------------------------------------------------- связь

- (void)findServer {
    [_addr resignFirstResponder];
    _result.textColor = [UIColor whiteColor];
    _result.text = @"Ищу сервер в сети… (на ПК должен быть запущен «Мое_ютуб сервер»)";
    [MYDiscovery discoverWithTimeout:4.0 completion:^(NSString *hostPort, NSString *name) {
        if (!hostPort) {
            _result.textColor = [UIColor orangeColor];
            _result.text = @"Сервер не найден. Проверьте, что он запущен, а iPad и ПК в одной сети Wi-Fi. "
                           @"Если ПК раздаёт Wi-Fi сам (точка доступа), подключите iPad к ней. Можно ввести адрес вручную.";
            return;
        }
        _addr.text = hostPort;
        [self save];
        _result.textColor = [UIColor greenColor];
        _result.text = [NSString stringWithFormat:@"Нашёл сервер%@: %@", [name length] ? [NSString stringWithFormat:@" «%@»", name] : @"", hostPort];
        [self refreshMemory];
    }];
}

- (void)testConnection {
    [_addr resignFirstResponder];
    [self save];
    _result.textColor = [UIColor whiteColor];
    _result.text = @"Проверяю…";
    [MYApi getPath:@"/api/ping" timeout:8 completion:^(NSDictionary *j, NSString *err) {
        if (err || ![[j objectForKey:@"app"] isEqual:@"moe_youtube"]) {
            _result.textColor = [UIColor redColor];
            _result.text = err ? err : @"По этому адресу отвечает не «Мое_ютуб сервер».";
            return;
        }
        BOOL ff = [[j objectForKey:@"ffmpeg"] boolValue];
        NSArray *js = [j objectForKey:@"js"];
        NSString *yt = [j objectForKey:@"ytdlp"];
        BOOL ok = ff && [js count] > 0 && [yt length] > 0;
        _result.textColor = ok ? [UIColor greenColor] : [UIColor orangeColor];
        _result.text = [NSString stringWithFormat:
            @"Связь есть. Сервер %@, yt-dlp %@.\nffmpeg: %@, JS-движок: %@\nПодписок на сервере: %d%@",
            [j objectForKey:@"version"], [yt length] ? yt : @"НЕТ", ff ? @"есть" : @"НЕТ",
            ([js count] > 0) ? [js componentsJoinedByString:@", "] : @"НЕТ", [[j objectForKey:@"subs"] intValue],
            ok ? @"" : @"\nСервер запущен не полностью — см. окно сервера."];
        [self refreshMemory];
    }];
}

// ---------------------------------------------------------------- память

- (void)refreshMemory {
    _dlLabel.text = [NSString stringWithFormat:@"Скачано на iPad: %@ (удалять — во вкладке «Скачанные», смахнуть влево)",
                     [MYApi formatBytes:[[MYDownloads shared] totalBytes]]];
    [MYApi getPath:@"/api/cache" timeout:8 completion:^(NSDictionary *j, NSString *err) {
        if (err || !j) { _cacheLabel.text = @"Кэш на ПК: нет связи с сервером"; return; }
        _cacheLabel.text = [NSString stringWithFormat:@"Кэш на ПК: %@ (%d файлов, лимит %.0f ГБ)",
                            [MYApi formatBytes:[[j objectForKey:@"bytes"] unsignedLongLongValue]],
                            [[j objectForKey:@"files"] intValue], [[j objectForKey:@"limit_gb"] doubleValue]];
    }];
}

- (void)askClearCache {
    UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Очистить кэш на ПК?"
                                                message:@"Подготовленные видео удалятся с ПК, при следующем просмотре они подготовятся заново. Скачанное на iPad не затрагивается."
                                               delegate:self cancelButtonTitle:@"Отмена" otherButtonTitles:@"Очистить", nil];
    [a show];
}

- (void)alertView:(UIAlertView *)a clickedButtonAtIndex:(NSInteger)i {
    if (i == a.cancelButtonIndex) return;
    [MYApi getPath:@"/api/cache/clear?confirm=1" timeout:30 completion:^(NSDictionary *j, NSString *err) {
        _result.textColor = err ? [UIColor redColor] : [UIColor greenColor];
        _result.text = err ? err : [NSString stringWithFormat:@"Освобождено на ПК: %@",
                                    [MYApi formatBytes:[[j objectForKey:@"freed"] unsignedLongLongValue]]];
        [self refreshMemory];
    }];
}

- (void)showWhatsNew {
    UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Что нового" message:[MYSettingsController whatsNewText] delegate:nil
                                      cancelButtonTitle:@"OK" otherButtonTitles:nil];
    [a show];
}

@end
