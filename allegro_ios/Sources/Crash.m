#import "Crash.h"
#import <mach/mach.h>
#include <signal.h>
#include <fcntl.h>
#include <unistd.h>
#include <string.h>
#include <stdio.h>
#include <execinfo.h>

static char gRunPath[1024], gCrashPath[1024], gBuf[400];
static int gTrack, gDiff, gSpeed, gWarn;
static double gLastWrite;

static unsigned long ResMB(void) {
    struct task_basic_info i; mach_msg_type_number_t c = TASK_BASIC_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_BASIC_INFO, (task_info_t)&i, &c) == KERN_SUCCESS) return (unsigned long)(i.resident_size >> 20);
    return 0;
}
static unsigned long FreeMB(void) {
    vm_statistics_data_t v; mach_msg_type_number_t c = HOST_VM_INFO_COUNT;
    if (host_statistics(mach_host_self(), HOST_VM_INFO, (host_info_t)&v, &c) == KERN_SUCCESS) return (unsigned long)(((unsigned long long)v.free_count * vm_page_size) >> 20);
    return 0;
}
static void WriteFile(const char *path, const char *s) {
    int fd = open(path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd >= 0) { write(fd, s, strlen(s)); close(fd); }
}
static void Sig(int sig) {
    char out[700];
    void *bt[14]; int n = backtrace(bt, 14);
    int len = snprintf(out, sizeof(out), "СИГНАЛ %d\n%s\nстек:", sig, gBuf);
    int fd = open(gCrashPath, O_WRONLY | O_CREAT | O_TRUNC, 0644);
    if (fd >= 0) {
        write(fd, out, len);
        for (int i = 0; i < n; i++) { char a[24]; int l = snprintf(a, sizeof(a), " %p", bt[i]); write(fd, a, l); }
        write(fd, "\n", 1); close(fd);
    }
    unlink(gRunPath);
    signal(sig, SIG_DFL); raise(sig);
}
static void Exc(NSException *e) {
    NSString *s = [NSString stringWithFormat:@"ИСКЛЮЧЕНИЕ %@: %@\n%s\n%@", e.name, e.reason, gBuf, [[e callStackSymbols] componentsJoinedByString:@" | "]];
    WriteFile(gCrashPath, [s UTF8String]);
    unlink(gRunPath);
}

void AGCrashInstall(void) {
    NSString *d = [NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES) objectAtIndex:0];
    strlcpy(gRunPath, [[d stringByAppendingPathComponent:@"allegro_run.txt"] fileSystemRepresentation], sizeof(gRunPath));
    strlcpy(gCrashPath, [[d stringByAppendingPathComponent:@"allegro_crash.txt"] fileSystemRepresentation], sizeof(gCrashPath));
    NSSetUncaughtExceptionHandler(&Exc);
    int sigs[] = {SIGSEGV, SIGBUS, SIGABRT, SIGILL, SIGFPE, SIGTRAP};
    for (int i = 0; i < 6; i++) signal(sigs[i], Sig);
}

static void Compose(double clock, int done, int total) {
    snprintf(gBuf, sizeof(gBuf), "пьеса %d, сложность %d, скорость %d, время %.1f с, нот пройдено %d из %d, память приложения %lu МБ, свободно %lu МБ, предупреждений о памяти %d",
             gTrack, gDiff, gSpeed, clock, done, total, ResMB(), FreeMB(), gWarn);
}
void AGRunBegin(int track, int diff, int speed) {
    gTrack = track; gDiff = diff; gSpeed = speed; gWarn = 0; gLastWrite = 0;
    Compose(-1, 0, 0);
    WriteFile(gRunPath, gBuf);
}
void AGRunTick(double clock, int done, int total) {
    if (clock - gLastWrite < 2.0 && clock >= gLastWrite) return;
    gLastWrite = clock;
    Compose(clock, done, total);
    WriteFile(gRunPath, gBuf);
}
void AGRunEnd(void) { if (gRunPath[0]) unlink(gRunPath); }
void AGMemoryWarning(void) { gWarn++; }

NSString *AGCrashReport(void) {
    NSFileManager *fm = [NSFileManager defaultManager];
    NSString *crash = [NSString stringWithContentsOfFile:[NSString stringWithUTF8String:gCrashPath] encoding:NSUTF8StringEncoding error:nil];
    NSString *run = [NSString stringWithContentsOfFile:[NSString stringWithUTF8String:gRunPath] encoding:NSUTF8StringEncoding error:nil];
    [fm removeItemAtPath:[NSString stringWithUTF8String:gCrashPath] error:nil];
    [fm removeItemAtPath:[NSString stringWithUTF8String:gRunPath] error:nil];
    if ([crash length]) return crash;
    if ([run length]) return [NSString stringWithFormat:@"Система закрыла приложение без сигнала (обычно нехватка памяти).\nПоследнее состояние: %@", run];
    return nil;
}
