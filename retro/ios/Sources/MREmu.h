#import <Foundation/Foundation.h>

// Хост ядер libretro: загрузка ядра, поток эмуляции, звук, ввод, сохранения.
@interface MREmu : NSObject
+ (MREmu *)shared;

@property (nonatomic, readonly) BOOL running;
@property (nonatomic, readonly) NSString *error;       // что пошло не так при запуске
@property (nonatomic, readonly) NSString *coreName;
@property (nonatomic, assign) BOOL fastForward;
@property (nonatomic, assign) BOOL soundOn;
@property (nonatomic, assign) BOOL paused;             // пауза при сворачивании
@property (nonatomic, assign) float volume;            // 0…1
@property (nonatomic, readonly) float aspect;
@property (nonatomic, readonly) double fps;

- (BOOL)startGameAtPath:(NSString *)gamePath coreId:(NSString *)cid;   // YES — ядро загрузило игру
- (void)stop;                                           // сохраняет SRAM
- (void)reset;
- (void)setPadMask:(unsigned)mask;                      // экранные кнопки
- (void)setCadeMask:(unsigned)mask;                     // iCade / клавиатура

// последний кадр (RGB565). YES — кадр новый с прошлого вызова. Нужно вызвать unlockFrame.
- (BOOL)lockFrame:(const unsigned short **)px width:(int *)w height:(int *)h;
- (void)unlockFrame;
- (int)maxWidth;
- (int)maxHeight;

- (BOOL)saveStateSlot:(int)slot;
- (BOOL)loadStateSlot:(int)slot;
- (NSDate *)stateDateSlot:(int)slot;
- (void)flushSaveRam;
@end
