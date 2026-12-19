// Диагностика аварий: журнал последнего запуска, перехват сигналов и исключений, отчёт при следующем старте.
#import <Foundation/Foundation.h>
void AGCrashInstall(void);
void AGRunBegin(int track, int diff, int speed);
void AGRunTick(double clock, int notesDone, int notesTotal);   // дёшево; раз в ~2 с пишет файл
void AGRunEnd(void);                                           // штатный выход: файл удаляется
void AGMemoryWarning(void);
NSString *AGCrashReport(void);                                 // отчёт о прошлом запуске или nil; сбрасывает его
