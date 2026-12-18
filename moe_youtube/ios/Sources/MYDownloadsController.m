#import "MYDownloadsController.h"
#import "MYDownloads.h"
#import "MYVideoCell.h"
#import "MYApi.h"
#import "MYPlayer.h"

@implementation MYDownloadsController

- (id)initWithNibName:(NSString *)n bundle:(NSBundle *)b {
    self = [super initWithNibName:n bundle:b];
    if (self) {
        self.title = @"Скачанные";
        self.showsActionButton = NO;
    }
    return self;
}

- (void)viewDidLoad {
    [super viewDidLoad];
    [[NSNotificationCenter defaultCenter] addObserver:self selector:@selector(changed) name:MYDownloadsChanged object:nil];
}

- (void)viewWillAppear:(BOOL)animated {
    [super viewWillAppear:animated];
    [[MYDownloads shared] resumePending];
    [self reloadData];
}

- (void)changed { [self reloadData]; }

- (void)reloadData {
    [self setItems:[[MYDownloads shared] items]
         emptyText:@"Здесь будут видео, скачанные на iPad: в любом списке нажмите значок ⓘ справа и выберите «Скачать на iPad»."];
    unsigned long long total = [[MYDownloads shared] totalBytes];
    self.title = total > 0 ? [NSString stringWithFormat:@"Скачанные · %@", [MYApi formatBytes:total]] : @"Скачанные";
}

- (NSString *)metaForItem:(NSDictionary *)it {
    NSString *st = [it objectForKey:@"state"];
    BOOL audio = [[it objectForKey:@"audio"] boolValue];
    NSString *kind = audio ? @"звук" : [NSString stringWithFormat:@"%dp", [[it objectForKey:@"q"] intValue]];
    int pct = [[it objectForKey:@"percent"] intValue];
    unsigned long long bytes = [[it objectForKey:@"bytes"] unsignedLongLongValue];
    unsigned long long total = [[it objectForKey:@"total"] unsignedLongLongValue];
    if ([st isEqualToString:@"done"]) return [NSString stringWithFormat:@"Готово · %@ · %@", kind, [MYApi formatBytes:bytes]];
    if ([st isEqualToString:@"queued"]) return @"В очереди";
    if ([st isEqualToString:@"preparing"]) return [NSString stringWithFormat:@"Готовлю на ПК: %d%%", pct];
    if ([st isEqualToString:@"downloading"]) {
        return total > 0 ? [NSString stringWithFormat:@"Скачиваю: %d%% (%@ из %@)", pct, [MYApi formatBytes:bytes], [MYApi formatBytes:total]]
                         : [NSString stringWithFormat:@"Скачиваю: %@", [MYApi formatBytes:bytes]];
    }
    NSString *e = [it objectForKey:@"error"];
    return [NSString stringWithFormat:@"Ошибка: %@", [e length] ? e : @"неизвестно"];
}

- (UITableViewCell *)tableView:(UITableView *)tv cellForRowAtIndexPath:(NSIndexPath *)ip {
    MYVideoCell *cell = (MYVideoCell *)[super tableView:tv cellForRowAtIndexPath:ip];
    NSDictionary *it = [self.items objectAtIndex:ip.row];
    NSString *st = [it objectForKey:@"state"];
    BOOL running = [st isEqualToString:@"preparing"] || [st isEqualToString:@"downloading"];
    cell.progress.hidden = !running;
    if (running) cell.progress.progress = [[it objectForKey:@"percent"] floatValue] / 100.0f;
    return cell;
}

- (void)playItem:(NSDictionary *)it {
    NSString *st = [it objectForKey:@"state"];
    if ([st isEqualToString:@"done"]) {
        NSString *p = [[MYDownloads shared] localPathForItem:it];
        if (p) [[MYPlayer shared] playLocalPath:p item:it];
        else [self alertText:@"Файл не найден. Удалите запись и скачайте заново."];
    } else if ([st isEqualToString:@"error"]) {
        [[MYDownloads shared] retry:it];
        [self flash:@"Пробую продолжить загрузку…"];
    }
}

- (BOOL)canDeleteRow:(NSInteger)row { return YES; }

- (void)deleteRow:(NSInteger)row {
    [[MYDownloads shared] remove:[self.items objectAtIndex:row]];
}

- (void)dealloc { [[NSNotificationCenter defaultCenter] removeObserver:self]; }

@end
