#import "MRPanels.h"
#import "MRCatalog.h"
#import "MRLibrary.h"
#import "MRGamepad.h"
#import "MRWifi.h"

static NSString *SizeText(long long b) {
    if (b >= 1048576) return [NSString stringWithFormat:@"%.1f МБ", b / 1048576.0];
    return [NSString stringWithFormat:@"%d КБ", (int)(b / 1024)];
}

// ---- ядра ----
@implementation MRCoresController {
    NSMutableArray *_groups;   // NSDictionary: console (dict), cores
}
- (id)init { return [super initWithStyle:UITableViewStyleGrouped]; }

- (void)viewDidLoad {
    [super viewDidLoad];
    self.title = @"Ядра консолей";
    self.navigationItem.rightBarButtonItem = [[UIBarButtonItem alloc] initWithBarButtonSystemItem:UIBarButtonSystemItemAdd target:self action:@selector(addCore)];
}
- (void)reload {
    [MRCatalog rescanUserCores];
    _groups = [NSMutableArray array];
    for (NSDictionary *c in [MRCatalog consoles]) {
        NSArray *cs = [MRCatalog coresForConsole:[c objectForKey:@"key"]];
        if (cs.count) [_groups addObject:[NSDictionary dictionaryWithObjectsAndKeys:c, @"console", cs, @"cores", nil]];
    }
    [self.tableView reloadData];
}
- (void)viewWillAppear:(BOOL)a { [super viewWillAppear:a]; [self reload]; }

- (void)addCore {
    UIAlertView *a = [[UIAlertView alloc] initWithTitle:@"Добавить ядро"
        message:@"Положите файл ядра вида имя_libretro_ios.dylib (только armv7, iOS 5) в папку cores программы: через iTunes («Общие файлы»), Filza или SSH. Затем вернитесь сюда — список обновится сам."
        delegate:nil cancelButtonTitle:@"OK" otherButtonTitles:nil];
    [a show];
}

- (NSInteger)numberOfSectionsInTableView:(UITableView *)t { return _groups.count + 1; }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return s == 0 ? 1 : [[[_groups objectAtIndex:s - 1] objectForKey:@"cores"] count]; }
- (NSString *)tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s {
    return s == 0 ? nil : [[[_groups objectAtIndex:s - 1] objectForKey:@"console"] objectForKey:@"name"];
}
- (NSString *)tableView:(UITableView *)t titleForFooterInSection:(NSInteger)s {
    if (s != 0) return nil;
    return @"Галочка — ядро, которым запускаются игры этой консоли. Тяжёлые ядра (PlayStation, DS, аркады) на iPad 1 могут идти медленно.";
}
- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    UITableViewCell *c = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleSubtitle reuseIdentifier:nil];
    if (ip.section == 0) {
        c.textLabel.text = [NSString stringWithFormat:@"Всего ядер: %d", [MRCatalog installedCoreCount]];
        c.detailTextLabel.text = [NSString stringWithFormat:@"Занимают %@", SizeText([MRCatalog installedCoreBytes])];
        c.selectionStyle = UITableViewCellSelectionStyleNone;
        return c;
    }
    NSDictionary *g = [_groups objectAtIndex:ip.section - 1];
    NSDictionary *k = [[g objectForKey:@"cores"] objectAtIndex:ip.row];
    NSString *cid = [k objectForKey:@"id"];
    c.textLabel.text = cid;
    c.textLabel.font = [UIFont fontWithName:@"Courier-Bold" size:16];
    c.detailTextLabel.text = [NSString stringWithFormat:@"%@ · %@", SizeText([[k objectForKey:@"bytes"] longLongValue]), [k objectForKey:@"note"]];
    NSString *sel = [MRCatalog selectedCoreIdForConsole:[[g objectForKey:@"console"] objectForKey:@"key"]];
    c.accessoryType = [sel isEqualToString:cid] ? UITableViewCellAccessoryCheckmark : UITableViewCellAccessoryNone;
    return c;
}
- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    [t deselectRowAtIndexPath:ip animated:YES];
    if (ip.section == 0) return;
    NSDictionary *g = [_groups objectAtIndex:ip.section - 1];
    NSDictionary *k = [[g objectForKey:@"cores"] objectAtIndex:ip.row];
    [MRCatalog selectCore:[k objectForKey:@"id"] forConsole:[[g objectForKey:@"console"] objectForKey:@"key"]];
    [t reloadSections:[NSIndexSet indexSetWithIndex:ip.section] withRowAnimation:UITableViewRowAnimationNone];
}
@end

// ---- текст ----
@implementation MRTextController {
    NSString *_text;
}
- (id)initWithTitle:(NSString *)title text:(NSString *)text {
    if ((self = [super initWithNibName:nil bundle:nil])) { self.title = title; _text = text; }
    return self;
}
- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }
- (void)loadView {
    UITextView *tv = [[UITextView alloc] initWithFrame:[[UIScreen mainScreen] bounds]];
    tv.editable = NO;
    tv.font = [UIFont systemFontOfSize:17];
    tv.text = _text;
    tv.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
    self.view = tv;
}
@end

// ---- настройки ----
static NSString *HelpGames(void) {
    return @"КАК ПОЛОЖИТЬ ИГРЫ\n\n"
    @"Игры лежат в папке ROMs, по одной папке на консоль: ROMs/NES, ROMs/SNES, ROMs/GameBoy, ROMs/GBA, ROMs/MegaDrive, ROMs/PlayStation и так далее. "
    @"Папки создаются при первом запуске.\n\n"
    @"Проще всего — по Wi-Fi: «Настройки → Загрузка игр по Wi-Fi», затем открыть показанный адрес в браузере компьютера и перетащить файлы.\n\n"
    @"Другие способы:\n• iTunes на компьютере: iPad → «Программы» → «Общие файлы» → Мое_ретро.\n• Filza на самом iPad (джейлбрейк): /var/mobile/Applications/…/Documents/ROMs.\n• SSH/SFTP с компьютера.\n\n"
    @"Файлы cue/bin для дисковых консолей: в списке показывается файл .cue (или .chd, .pbp), .bin лежит рядом.\n\n"
    @"BIOS кладите в папку system: для PlayStation — scph1001.bin (или scph5501.bin, scph7001.bin); без BIOS ядро pcsx_rearmed работает в упрощённом режиме, часть игр идёт хуже. Для Sega CD, PC-FX, 3DO, Atari 5200 и других тоже нужны свои BIOS.\n\n"
    @"Игры в программу не входят: используйте только свои копии.";
}
static NSString *HelpPad(void) {
    return @"ГЕЙМПАД\n\n"
    @"Работает сейчас:\n• Экранные кнопки — у каждой консоли свой набор (включаются в меню игры и в настройках).\n"
    @"• Bluetooth-геймпад в режиме iCade (8Bitdo и подобные, режим «iCade»): сперва соедините его в «Настройки iOS → Bluetooth», потом запускайте игру. Направления и 8 кнопок: 1 = B, 2 = A, 3 = Y, 4 = X, 5 = L, 6 = R, 7 = Select, 8 = Start.\n\n"
    @"Не проверено: на iPad 1 с iOS 5 нет настоящего приёма клавиш «нажато/отпущено» из обычной Bluetooth-клавиатуры, поэтому режим «клавиатура» для игр не работает — нужен именно режим iCade.\n\n"
    @"Не работает: Xbox/PlayStation/Switch-геймпады как MFi — система GameController есть только с iOS 7. Для DualShock 3 и Wiimote нужен отдельный твик BTstack из Cydia (джейлбрейк) — программа его не включает.";
}
static NSString *HelpPsx(void) {
    return @"PLAYSTATION\n\n"
    @"В программу сразу положены два ядра PlayStation: pcsx_rearmed (быстрое, для ARM — используется по умолчанию) и mednafen_psx (точное, на iPad 1 очень медленное).\n\n"
    @"iPad 1 — это процессор Apple A4 на 1 ГГц и 256 МБ памяти. Игры PlayStation на нём, скорее всего, будут идти с пропусками кадров и треском звука, а многие не запустятся вовсе. 2D-игры шансов больше.\n\n"
    @"Нужен образ диска (.cue + .bin, .chd, .pbp, .iso) и желательно BIOS в папке system.";
}

@implementation MRSettingsController
- (id)init { return [super initWithStyle:UITableViewStyleGrouped]; }
- (void)viewDidLoad { [super viewDidLoad]; self.title = @"Настройки"; }
- (NSInteger)numberOfSectionsInTableView:(UITableView *)t { return 5; }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return s == 0 ? 3 : (s == 1 ? 4 : (s == 2 ? 1 : (s == 3 ? 3 : 3))); }
- (NSString *)tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s {
    return s == 0 ? @"Игры" : (s == 1 ? @"Игра" : (s == 2 ? @"Экранные кнопки" : (s == 3 ? @"Справка" : @"О программе")));
}
- (void)swChanged:(UISwitch *)sw {
    NSString *k = sw.tag == 1 ? @"sound" : sw.tag == 2 ? @"smooth" : sw.tag == 3 ? @"buttons" : @"x";
    MRSetPref(k, sw.on);
}
- (void)volChanged:(UISlider *)s { MRSetPrefF(@"volume", s.value); }
- (void)opChanged:(UISlider *)s { MRSetPrefF(@"padopacity", s.value); }
- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    UITableViewCell *c = [[UITableViewCell alloc] initWithStyle:UITableViewCellStyleValue1 reuseIdentifier:nil];
    c.selectionStyle = UITableViewCellSelectionStyleNone;
    if (ip.section == 0) {
        c.selectionStyle = UITableViewCellSelectionStyleBlue;
        c.accessoryType = UITableViewCellAccessoryDisclosureIndicator;
        c.textLabel.text = ip.row == 0 ? @"Загрузка игр по Wi-Fi" : ip.row == 1 ? @"Геймпад" : @"Что видит программа (проверка игр)";
    } else if (ip.section == 1) {
        NSArray *n = [NSArray arrayWithObjects:@"Звук", @"Сглаживание картинки", @"Показывать кнопки", @"Громкость", nil];
        c.textLabel.text = [n objectAtIndex:ip.row];
        if (ip.row == 3) {
            UISlider *s = [[UISlider alloc] initWithFrame:CGRectMake(0, 0, 180, 30)];
            s.value = MRPrefF(@"volume", 1.0f);
            [s addTarget:self action:@selector(volChanged:) forControlEvents:UIControlEventValueChanged];
            c.accessoryView = s;
        } else {
            UISwitch *sw = [[UISwitch alloc] init];
            sw.tag = ip.row + 1;
            sw.on = MRPref(ip.row == 0 ? @"sound" : ip.row == 1 ? @"smooth" : @"buttons", YES);
            [sw addTarget:self action:@selector(swChanged:) forControlEvents:UIControlEventValueChanged];
            c.accessoryView = sw;
        }
    } else if (ip.section == 2) {
        c.textLabel.text = @"Прозрачность";
        UISlider *s = [[UISlider alloc] initWithFrame:CGRectMake(0, 0, 180, 30)];
        s.minimumValue = 0.15f; s.maximumValue = 0.95f;
        s.value = MRPrefF(@"padopacity", 0.55f);
        [s addTarget:self action:@selector(opChanged:) forControlEvents:UIControlEventValueChanged];
        c.accessoryView = s;
    } else if (ip.section == 3) {
        c.selectionStyle = UITableViewCellSelectionStyleBlue;
        c.accessoryType = UITableViewCellAccessoryDisclosureIndicator;
        NSArray *n = [NSArray arrayWithObjects:@"Как положить игры и BIOS", @"Геймпад", @"PlayStation", nil];
        c.textLabel.text = [n objectAtIndex:ip.row];
    } else {
        NSArray *n = [NSArray arrayWithObjects:@"Версия", @"Ядра", @"Для устройства", nil];
        c.textLabel.text = [n objectAtIndex:ip.row];
        c.detailTextLabel.text = ip.row == 0 ? [MRCatalog version] : ip.row == 1 ? [NSString stringWithFormat:@"%d", [MRCatalog installedCoreCount]] : @"iPad 1, iOS 5.1.1";
    }
    return c;
}
- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    [t deselectRowAtIndexPath:ip animated:YES];
    if (ip.section == 0) {
        if (ip.row == 0) [self.navigationController pushViewController:[[MRWifiController alloc] init] animated:YES];
        else if (ip.row == 1) [self.navigationController pushViewController:[[MRGamepadController alloc] init] animated:YES];
        else [self.navigationController pushViewController:[[MRTextController alloc] initWithTitle:@"Что видит программа" text:[MRLibrary diagnosticText]] animated:YES];
        return;
    }
    if (ip.section != 3) return;
    if (ip.row == 1) { [self.navigationController pushViewController:[[MRGamepadController alloc] init] animated:YES]; return; }
    NSString *title = ip.row == 0 ? @"Игры и BIOS" : ip.row == 1 ? @"Геймпад" : @"PlayStation";
    NSString *txt = ip.row == 0 ? HelpGames() : ip.row == 1 ? HelpPad() : HelpPsx();
    [self.navigationController pushViewController:[[MRTextController alloc] initWithTitle:title text:txt] animated:YES];
}
@end
