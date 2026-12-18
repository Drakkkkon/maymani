#import "MYLaterController.h"
#import "MYApi.h"

@implementation MYLaterController

- (id)initWithNibName:(NSString *)n bundle:(NSBundle *)b {
    self = [super initWithNibName:n bundle:b];
    if (self) {
        self.title = @"Смотреть позже";
        self.inLaterList = YES;
    }
    return self;
}

- (void)viewWillAppear:(BOOL)animated {
    [super viewWillAppear:animated];
    [self reloadData];
}

- (void)reloadData {
    [MYApi getPath:@"/api/later" timeout:20 completion:^(NSDictionary *j, NSString *err) {
        if (err) { [self setItems:[NSArray array] emptyText:err]; return; }
        NSArray *res = [j objectForKey:@"results"];
        [self setItems:([res isKindOfClass:[NSArray class]] ? res : [NSArray array])
             emptyText:@"Здесь пусто. В любом списке нажмите значок ⓘ справа и выберите «Смотреть позже»."];
    }];
}

- (BOOL)canDeleteRow:(NSInteger)row { return YES; }

- (void)deleteRow:(NSInteger)row {
    NSDictionary *it = [self.items objectAtIndex:row];
    NSMutableArray *a = [NSMutableArray arrayWithArray:self.items];
    [a removeObjectAtIndex:row];
    [self setItems:a emptyText:@"Здесь пусто."];
    [MYApi getPath:[NSString stringWithFormat:@"/api/later/remove?id=%@", [it objectForKey:@"id"]] timeout:15
        completion:^(NSDictionary *j, NSString *err) {}];
}

@end
