#import "MCSettings.h"
#import "MCStore.h"
#import "MCStation.h"
#import "MCVersion.h"

enum { RSwitch, RSeg, RSlider, RLink, RButton, RInfo };

@implementation MCSettingsController {
    NSArray *_rows;     // секции: [{h:заголовок, f:подпись, r:[{t,type,key,...}]}]
}

- (id)init { return [super initWithStyle:UITableViewStyleGrouped]; }
- (BOOL)shouldAutorotateToInterfaceOrientation:(UIInterfaceOrientation)o { return YES; }

static NSDictionary *Row(int type, NSString *title, NSString *key, NSArray *opts) {
    return [NSDictionary dictionaryWithObjectsAndKeys:[NSNumber numberWithInt:type], @"type", title, @"t", key ?: @"", @"k", opts ?: [NSArray array], @"o", nil];
}
static NSDictionary *Sec(NSString *h, NSString *f, NSArray *rows) { return [NSDictionary dictionaryWithObjectsAndKeys:h ?: @"", @"h", f ?: @"", @"f", rows, @"r", nil]; }

- (void)build {
    _rows = [NSArray arrayWithObjects:
        Sec(@"Чтение", @"В манге страницы идут справа налево. Разворот показывает две страницы рядом, когда iPad повёрнут горизонтально.", [NSArray arrayWithObjects:
            Row(RSwitch, @"Манга: справа налево", @"rtl", nil),
            Row(RSwitch, @"Разворот в альбомной", @"spread", nil),
            Row(RSwitch, @"Листание касанием по краям", @"edge", nil),
            Row(RSeg, @"Анимация", @"anim", [NSArray arrayWithObjects:@"Нет", @"Плавно", @"Загиб", nil]), nil]),
        Sec(@"Экран", nil, [NSArray arrayWithObjects:
            Row(RSwitch, @"Яркость как в системе", @"sysb", nil),
            Row(RSlider, @"Яркость", @"bright", nil),
            Row(RSlider, @"Тёплый тон", @"warm", nil),
            Row(RSeg, @"Фон", @"bg", [NSArray arrayWithObjects:@"Чёрный", @"Серый", @"Белый", nil]), nil]),
        Sec(@"Память", @"iPad 1 имеет мало памяти. Меньше страниц в кэше и сжатие больших сканов — меньше вылетов, но чуть медленнее листание.", [NSArray arrayWithObjects:
            Row(RSeg, @"Страниц в кэше", @"cache", [NSArray arrayWithObjects:@"1", @"3", @"5", nil]),
            Row(RSwitch, @"Сжимать большие сканы", @"compress", nil), nil]),
        Sec(@"Книги", @"Станция — программа «Мое_станция» на компьютере. Через неё книги попадают на iPad по Wi-Fi.", [NSArray arrayWithObjects:
            Row(RLink, @"Станция (Wi-Fi)", @"station", nil),
            Row(RSwitch, @"Искать станцию при запуске", @"autochk", nil),
            Row(RSwitch, @"Скачивать новое само", @"autodl", nil),
            Row(RButton, @"Очистить кэш обложек", @"clearcovers", nil), nil]),
        Sec(@"О программе", nil, [NSArray arrayWithObjects:
            Row(RInfo, @"iPad Comics", @"ver", nil),
            Row(RInfo, @"Открывает", @"fmt", nil),
            Row(RInfo, @"Пока не открывает", @"nofmt", nil), nil]),
        nil];
}

- (void)viewDidLoad {
    [super viewDidLoad]; self.title = @"Настройки"; [self build];
    [[NSNotificationCenter defaultCenter] addObserver:self.tableView selector:@selector(reloadData) name:MCStationChanged object:nil];
}
- (void)dealloc { [[NSNotificationCenter defaultCenter] removeObserver:self.tableView]; }
- (void)viewWillAppear:(BOOL)animated { [super viewWillAppear:animated]; [self.tableView reloadData]; }

- (NSInteger)numberOfSectionsInTableView:(UITableView *)t { return (NSInteger)[_rows count]; }
- (NSInteger)tableView:(UITableView *)t numberOfRowsInSection:(NSInteger)s { return (NSInteger)[[[_rows objectAtIndex:s] objectForKey:@"r"] count]; }
- (NSString *)tableView:(UITableView *)t titleForHeaderInSection:(NSInteger)s { return [[_rows objectAtIndex:s] objectForKey:@"h"]; }
- (NSString *)tableView:(UITableView *)t titleForFooterInSection:(NSInteger)s { NSString *f = [[_rows objectAtIndex:s] objectForKey:@"f"]; return [f length] ? f : nil; }

- (BOOL)boolFor:(NSString *)k {
    MCStore *s = MCStore.shared;
    if ([k isEqualToString:@"rtl"]) return s.mangaRTL; if ([k isEqualToString:@"spread"]) return s.spreadLandscape; if ([k isEqualToString:@"edge"]) return s.edgeTap;
    if ([k isEqualToString:@"sysb"]) return s.brightness < 0; if ([k isEqualToString:@"compress"]) return s.compress;
    if ([k isEqualToString:@"autochk"]) return s.autoCheckStation; if ([k isEqualToString:@"autodl"]) return s.autoDownload;
    return NO;
}
- (void)setBool:(BOOL)v for:(NSString *)k {
    MCStore *s = MCStore.shared;
    if ([k isEqualToString:@"rtl"]) s.mangaRTL = v; else if ([k isEqualToString:@"spread"]) s.spreadLandscape = v; else if ([k isEqualToString:@"edge"]) s.edgeTap = v;
    else if ([k isEqualToString:@"sysb"]) s.brightness = v ? -1 : MAX(0.05f, [UIScreen mainScreen].brightness);
    else if ([k isEqualToString:@"compress"]) s.compress = v; else if ([k isEqualToString:@"autochk"]) s.autoCheckStation = v; else if ([k isEqualToString:@"autodl"]) s.autoDownload = v;
}
- (NSInteger)segFor:(NSString *)k {
    MCStore *s = MCStore.shared;
    if ([k isEqualToString:@"anim"]) return s.pageAnim; if ([k isEqualToString:@"bg"]) return s.background;
    if ([k isEqualToString:@"cache"]) return s.cachePages <= 1 ? 0 : (s.cachePages <= 3 ? 1 : 2);
    return 0;
}

- (UITableViewCell *)tableView:(UITableView *)t cellForRowAtIndexPath:(NSIndexPath *)ip {
    NSDictionary *r = [[[_rows objectAtIndex:ip.section] objectForKey:@"r"] objectAtIndex:ip.row];
    int type = [[r objectForKey:@"type"] intValue]; NSString *k = [r objectForKey:@"k"];
    UITableViewCell *c = [[UITableViewCell alloc] initWithStyle:(type == RInfo || type == RLink) ? UITableViewCellStyleValue1 : UITableViewCellStyleDefault reuseIdentifier:nil];
    c.textLabel.text = [r objectForKey:@"t"]; c.selectionStyle = UITableViewCellSelectionStyleNone;
    NSInteger tag = ip.section * 100 + ip.row;
    if (type == RSwitch) {
        UISwitch *sw = [[UISwitch alloc] init]; sw.on = [self boolFor:k]; sw.tag = tag; [sw addTarget:self action:@selector(switched:) forControlEvents:UIControlEventValueChanged]; c.accessoryView = sw;
    } else if (type == RSeg) {
        UISegmentedControl *sg = [[UISegmentedControl alloc] initWithItems:[r objectForKey:@"o"]]; sg.segmentedControlStyle = UISegmentedControlStyleBar;
        sg.frame = CGRectMake(0, 0, 100 + 70 * [[r objectForKey:@"o"] count], 30); sg.selectedSegmentIndex = [self segFor:k]; sg.tag = tag;
        [sg addTarget:self action:@selector(segged:) forControlEvents:UIControlEventValueChanged]; c.accessoryView = sg;
    } else if (type == RSlider) {
        UISlider *sl = [[UISlider alloc] initWithFrame:CGRectMake(0, 0, 260, 30)]; sl.tag = tag;
        if ([k isEqualToString:@"bright"]) { sl.minimumValue = 0.05f; sl.maximumValue = 1; sl.value = MCStore.shared.brightness < 0 ? [UIScreen mainScreen].brightness : MCStore.shared.brightness; sl.enabled = MCStore.shared.brightness >= 0; }
        else { sl.minimumValue = 0; sl.maximumValue = 1; sl.value = MCStore.shared.warm; }
        [sl addTarget:self action:@selector(slid:) forControlEvents:UIControlEventValueChanged]; c.accessoryView = sl;
    } else if (type == RLink) {
        MCStation *st = MCStation.shared;
        c.detailTextLabel.text = st.pendingCount > 0 ? [NSString stringWithFormat:@"новых: %ld", (long)st.pendingCount] : (st.status == MCStationConnected ? @"на связи" : @"");
        c.accessoryType = UITableViewCellAccessoryDisclosureIndicator; c.selectionStyle = UITableViewCellSelectionStyleBlue;
    } else if (type == RButton) {
        c.textLabel.textAlignment = UITextAlignmentCenter; c.textLabel.textColor = [UIColor colorWithRed:0.22f green:0.33f blue:0.53f alpha:1]; c.selectionStyle = UITableViewCellSelectionStyleBlue;
        unsigned long long b = MCStore.shared.coverCacheBytes;
        c.textLabel.text = [NSString stringWithFormat:@"Очистить кэш обложек (%.1f МБ)", b / 1048576.0];
    } else {
        c.detailTextLabel.numberOfLines = 2;
        if ([k isEqualToString:@"ver"]) c.detailTextLabel.text = MC_APP_VERSION;
        else if ([k isEqualToString:@"fmt"]) c.detailTextLabel.text = @"CBZ, ZIP, PDF, папки";
        else c.detailTextLabel.text = @"CBR, CB7, EPUB";
    }
    return c;
}

- (void)switched:(UISwitch *)sw {
    NSDictionary *r = [[[_rows objectAtIndex:sw.tag / 100] objectForKey:@"r"] objectAtIndex:sw.tag % 100];
    [self setBool:sw.on for:[r objectForKey:@"k"]];
    if ([[r objectForKey:@"k"] isEqualToString:@"sysb"]) [self.tableView reloadData];
}
- (void)segged:(UISegmentedControl *)sg {
    NSString *k = [[[[_rows objectAtIndex:sg.tag / 100] objectForKey:@"r"] objectAtIndex:sg.tag % 100] objectForKey:@"k"]; MCStore *s = MCStore.shared;
    if ([k isEqualToString:@"anim"]) s.pageAnim = sg.selectedSegmentIndex; else if ([k isEqualToString:@"bg"]) s.background = sg.selectedSegmentIndex;
    else if ([k isEqualToString:@"cache"]) s.cachePages = (sg.selectedSegmentIndex == 0 ? 1 : (sg.selectedSegmentIndex == 1 ? 3 : 5));
}
- (void)slid:(UISlider *)sl {
    NSString *k = [[[[_rows objectAtIndex:sl.tag / 100] objectForKey:@"r"] objectAtIndex:sl.tag % 100] objectForKey:@"k"];
    if ([k isEqualToString:@"bright"]) MCStore.shared.brightness = sl.value; else MCStore.shared.warm = sl.value;
}

- (void)tableView:(UITableView *)t didSelectRowAtIndexPath:(NSIndexPath *)ip {
    [t deselectRowAtIndexPath:ip animated:YES];
    NSString *k = [[[[_rows objectAtIndex:ip.section] objectForKey:@"r"] objectAtIndex:ip.row] objectForKey:@"k"];
    if ([k isEqualToString:@"station"]) [self.navigationController pushViewController:[[MCStationController alloc] init] animated:YES];
    else if ([k isEqualToString:@"clearcovers"]) { [MCStore.shared clearCoverCache]; [t reloadData]; }
}
@end
