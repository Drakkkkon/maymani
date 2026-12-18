#import "MYStore.h"

static NSString *const kRecentKey = @"moe_recent";
static NSString *const kPosKey = @"moe_positions";
static NSString *const kSpeedKey = @"moe_speed";
static NSString *const kSleepKey = @"moe_sleep_min";
static NSString *const kVerKey = @"moe_last_version";
static const NSInteger kMaxRecent = 40;

@implementation MYStore

+ (NSUserDefaults *)d { return [NSUserDefaults standardUserDefaults]; }

+ (NSDictionary *)cleanItem:(NSDictionary *)item {
    NSMutableDictionary *o = [NSMutableDictionary dictionary];
    NSArray *keys = [NSArray arrayWithObjects:@"id", @"title", @"channel", @"channel_id", @"duration", @"views", nil];
    for (NSString *k in keys) {
        id v = [item objectForKey:k];
        if ([v isKindOfClass:[NSString class]] || [v isKindOfClass:[NSNumber class]]) [o setObject:v forKey:k];
    }
    return o;
}

+ (NSArray *)recent {
    NSArray *a = [[self d] arrayForKey:kRecentKey];
    return a ? a : [NSArray array];
}

+ (void)rememberItem:(NSDictionary *)item {
    NSDictionary *c = [self cleanItem:item];
    NSString *vid = [c objectForKey:@"id"];
    if ([vid length] == 0) return;
    NSMutableArray *a = [NSMutableArray arrayWithArray:[self recent]];
    for (NSInteger i = (NSInteger)[a count] - 1; i >= 0; i--) {
        if ([[[a objectAtIndex:i] objectForKey:@"id"] isEqual:vid]) [a removeObjectAtIndex:i];
    }
    [a insertObject:c atIndex:0];
    while ((NSInteger)[a count] > kMaxRecent) [a removeLastObject];
    [[self d] setObject:a forKey:kRecentKey];
    [[self d] synchronize];
}

+ (void)clearRecent {
    [[self d] removeObjectForKey:kRecentKey];
    [[self d] synchronize];
}

+ (double)positionForId:(NSString *)vid {
    NSDictionary *all = [[self d] dictionaryForKey:kPosKey];
    NSArray *e = [all objectForKey:vid];
    if (![e isKindOfClass:[NSArray class]] || [e count] < 1) return 0;
    return [[e objectAtIndex:0] doubleValue];
}

+ (void)savePosition:(double)pos duration:(double)dur forId:(NSString *)vid {
    if ([vid length] == 0 || pos < 1) return;
    NSMutableDictionary *all = [NSMutableDictionary dictionaryWithDictionary:[[self d] dictionaryForKey:kPosKey]];
    NSArray *e = [NSArray arrayWithObjects:[NSNumber numberWithDouble:pos], [NSNumber numberWithDouble:dur],
                  [NSNumber numberWithDouble:[[NSDate date] timeIntervalSince1970]], nil];
    [all setObject:e forKey:vid];
    if ([all count] > 350) {
        NSArray *keys = [all keysSortedByValueUsingComparator:^NSComparisonResult(id a, id b) {
            return [[a objectAtIndex:2] compare:[b objectAtIndex:2]];
        }];
        for (NSUInteger i = 0; i < [keys count] - 300; i++) [all removeObjectForKey:[keys objectAtIndex:i]];
    }
    [[self d] setObject:all forKey:kPosKey];
}

+ (void)clearPositionForId:(NSString *)vid {
    NSMutableDictionary *all = [NSMutableDictionary dictionaryWithDictionary:[[self d] dictionaryForKey:kPosKey]];
    [all removeObjectForKey:vid];
    [[self d] setObject:all forKey:kPosKey];
}

+ (float)speed {
    float s = [[self d] floatForKey:kSpeedKey];
    return (s >= 0.7f && s <= 2.0f) ? s : 1.0f;
}
+ (void)setSpeed:(float)s { [[self d] setFloat:s forKey:kSpeedKey]; [[self d] synchronize]; }

+ (NSInteger)sleepMinutes { return [[self d] integerForKey:kSleepKey]; }
+ (void)setSleepMinutes:(NSInteger)m { [[self d] setInteger:m forKey:kSleepKey]; [[self d] synchronize]; }

+ (NSString *)lastVersionSeen { return [[self d] stringForKey:kVerKey]; }
+ (void)setLastVersionSeen:(NSString *)v { [[self d] setObject:v forKey:kVerKey]; [[self d] synchronize]; }

@end
