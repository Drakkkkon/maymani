#import <UIKit/UIKit.h>

extern NSString *const MCStationChanged;

typedef enum { MCStationIdle = 0, MCStationSearching, MCStationConnected, MCStationNotFound, MCStationOld } MCStationStatus;

// Клиент «Мое_станция» (программа на ПК): находит её по Wi-Fi, спрашивает, что нового, и докачивает комиксы в Documents/Comics.
@interface MCStation : NSObject
+ (MCStation *)shared;
@property (nonatomic, readonly) MCStationStatus status;
@property (nonatomic, readonly, copy) NSString *host;          // host:port
@property (nonatomic, readonly, copy) NSString *name;          // имя компьютера
@property (nonatomic, readonly, copy) NSString *version;
@property (nonatomic, readonly, copy) NSString *errorText;
@property (nonatomic, readonly) NSInteger pendingCount;        // сколько новых ждёт
@property (nonatomic, readonly) unsigned long long pendingBytes;
@property (nonatomic, readonly) NSInteger totalOnStation;
@property (nonatomic, readonly) BOOL downloading;
@property (nonatomic, readonly) NSInteger doneCount, totalCount, failedCount;
@property (nonatomic, readonly, copy) NSString *currentName;
@property (nonatomic, readonly) float currentProgress;         // 0…1 для текущего файла
@property (nonatomic, readonly) float overallProgress;         // 0…1 по всем

- (void)refresh;                    // найти станцию и получить список (с показом статуса)
- (void)refreshQuietly;             // то же при запуске: если включено «скачивать само» — сразу качает
- (void)downloadPending;
- (void)cancel;
- (void)forgetDeleted;              // снова разрешить присылать то, что удалили на iPad
@end

@interface MCStationController : UITableViewController <UITextFieldDelegate>
@end
