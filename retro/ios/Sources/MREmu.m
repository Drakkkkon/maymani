#import "MREmu.h"
#import "MRCatalog.h"
#import <dlfcn.h>
#import <pthread.h>
#import <stdarg.h>
#import <mach/mach_time.h>
#import <AudioToolbox/AudioToolbox.h>

// ---- минимальные типы libretro (без заголовка) ----
typedef struct { const char *path; const void *data; size_t size; const char *meta; } rgame_info;
typedef struct { const char *library_name; const char *library_version; const char *valid_extensions; bool need_fullpath; bool block_extract; } rsys_info;
typedef struct { unsigned base_width, base_height, max_width, max_height; float aspect_ratio; } rgeom;
typedef struct { double fps; double sample_rate; } rtiming;
typedef struct { rgeom geometry; rtiming timing; } rav_info;
typedef struct { const char *key; const char *value; } rvariable;
typedef void (*rlog_t)(int level, const char *fmt, ...);
typedef struct { rlog_t log; } rlog_cb;

typedef bool (*renv_t)(unsigned, void *);
typedef void (*rvideo_t)(const void *, unsigned, unsigned, size_t);
typedef void (*raudio_t)(short, short);
typedef size_t (*raudiob_t)(const short *, size_t);
typedef void (*rpoll_t)(void);
typedef short (*rinput_t)(unsigned, unsigned, unsigned, unsigned);

#define FN(ret, name, args) static ret (*name##_f) args
FN(void, set_environment, (renv_t));
FN(void, set_video_refresh, (rvideo_t));
FN(void, set_audio_sample, (raudio_t));
FN(void, set_audio_sample_batch, (raudiob_t));
FN(void, set_input_poll, (rpoll_t));
FN(void, set_input_state, (rinput_t));
FN(void, init, (void));
FN(void, deinit, (void));
FN(void, get_system_info, (rsys_info *));
FN(void, get_system_av_info, (rav_info *));
FN(void, reset, (void));
FN(void, run, (void));
FN(size_t, serialize_size, (void));
FN(bool, serialize, (void *, size_t));
FN(bool, unserialize, (const void *, size_t));
FN(bool, load_game, (const rgame_info *));
FN(void, unload_game, (void));
FN(void *, get_memory_data, (unsigned));
FN(size_t, get_memory_size, (unsigned));

// ---- общее состояние (ядра работают с глобальными переменными, поэтому один экземпляр) ----
static MREmu *gEmu = nil;
static void *gLib = NULL;
static volatile unsigned gPad = 0, gCade = 0;
static int gPixFmt = 0;               // 0=0RGB1555, 1=XRGB8888, 2=RGB565
static pthread_mutex_t gFrameLock = PTHREAD_MUTEX_INITIALIZER;
static unsigned short *gFrame = NULL;  // RGB565, плотно
static int gFW = 0, gFH = 0, gFCap = 0;
static volatile int gFrameNew = 0;
static int gMaxW = 512, gMaxH = 512;
static float gAspect = 4.0f / 3.0f;
static double gFps = 60.0, gRate = 44100.0;
static char gSysDir[1024], gSaveDir[1024], gLibPath[1024];
static NSString *gErr = nil;

// звук: кольцевой буфер стерео int16
#define RING_FRAMES 65536
static short *gRing = NULL;
static volatile unsigned gRingR = 0, gRingW = 0;   // в кадрах
static AudioQueueRef gQueue = NULL;
static volatile int gAudioOn = 1;
static volatile float gVol = 1.0f;

static void audio_cb(void *ud, AudioQueueRef q, AudioQueueBufferRef b) {
    short *out = (short *)b->mAudioData;
    unsigned frames = b->mAudioDataBytesCapacity / 4;
    unsigned avail = (gRingW - gRingR) & (RING_FRAMES * 2 - 1);
    unsigned n = avail < frames ? avail : frames;
    float v = gAudioOn ? gVol : 0.0f;
    for (unsigned i = 0; i < n; i++) {
        unsigned idx = (gRingR + i) & (RING_FRAMES - 1);
        int l = (int)(gRing[idx * 2] * v), r = (int)(gRing[idx * 2 + 1] * v);
        out[i * 2] = (short)l; out[i * 2 + 1] = (short)r;
    }
    for (unsigned i = n; i < frames; i++) { out[i * 2] = 0; out[i * 2 + 1] = 0; }
    gRingR = (gRingR + n) & (RING_FRAMES * 2 - 1);
    b->mAudioDataByteSize = frames * 4;
    AudioQueueEnqueueBuffer(q, b, 0, NULL);
}

static void ring_push(const short *d, size_t frames) {
    for (size_t i = 0; i < frames; i++) {
        unsigned used = (gRingW - gRingR) & (RING_FRAMES * 2 - 1);
        if (used >= RING_FRAMES - 1) break;             // переполнение: лишнее выбрасываем
        unsigned idx = gRingW & (RING_FRAMES - 1);
        gRing[idx * 2] = d[i * 2]; gRing[idx * 2 + 1] = d[i * 2 + 1];
        gRingW = (gRingW + 1) & (RING_FRAMES * 2 - 1);
    }
}

static void audio_start(double rate) {
    if (!gRing) gRing = (short *)calloc(RING_FRAMES * 2, sizeof(short));
    gRingR = gRingW = 0;
    AudioStreamBasicDescription f;
    memset(&f, 0, sizeof f);
    f.mSampleRate = rate; f.mFormatID = kAudioFormatLinearPCM;
    f.mFormatFlags = kLinearPCMFormatFlagIsSignedInteger | kLinearPCMFormatFlagIsPacked;
    f.mBitsPerChannel = 16; f.mChannelsPerFrame = 2; f.mBytesPerFrame = 4; f.mFramesPerPacket = 1; f.mBytesPerPacket = 4;
    if (AudioQueueNewOutput(&f, audio_cb, NULL, NULL, NULL, 0, &gQueue) != noErr) { gQueue = NULL; return; }
    for (int i = 0; i < 3; i++) {
        AudioQueueBufferRef b;
        AudioQueueAllocateBuffer(gQueue, 2048 * 4, &b);
        b->mAudioDataByteSize = 2048 * 4;
        memset(b->mAudioData, 0, 2048 * 4);
        AudioQueueEnqueueBuffer(gQueue, b, 0, NULL);
    }
    AudioQueueStart(gQueue, NULL);
}

static void audio_stop(void) {
    if (gQueue) { AudioQueueStop(gQueue, true); AudioQueueDispose(gQueue, true); gQueue = NULL; }
}

// ---- обратные вызовы ядра ----
static void log_cb(int level, const char *fmt, ...) { (void)level; (void)fmt; }

static bool env_cb(unsigned cmd, void *data) {
    switch (cmd & 0xFFFF) {
        case 1: return true;                                   // SET_ROTATION
        case 2: if (data) *(bool *)data = false; return true;  // GET_OVERSCAN
        case 3: if (data) *(bool *)data = true; return true;   // GET_CAN_DUPE
        case 6: return true;                                   // SET_MESSAGE
        case 8: return true;                                   // SET_PERFORMANCE_LEVEL
        case 9: if (data) *(const char **)data = gSysDir; return true;
        case 10: { int f = *(int *)data; if (f < 0 || f > 2) return false; gPixFmt = f; return true; }
        case 11: return true;                                  // SET_INPUT_DESCRIPTORS
        case 12: return true;                                  // SET_KEYBOARD_CALLBACK
        case 13: return false;                                 // SET_DISK_CONTROL_INTERFACE
        case 14: return false;                                 // SET_HW_RENDER: аппаратного рендера нет
        case 15: if (data) ((rvariable *)data)->value = NULL; return false; // GET_VARIABLE
        case 16: return true;                                  // SET_VARIABLES
        case 17: if (data) *(bool *)data = false; return true;// GET_VARIABLE_UPDATE
        case 18: return true;                                  // SET_SUPPORT_NO_GAME
        case 19: if (data) *(const char **)data = gLibPath; return true;
        case 24: if (data) *(unsigned long long *)data = (1ULL << 1); return true; // только джойпад
        case 27: if (data) ((rlog_cb *)data)->log = log_cb; return true;
        case 30: if (data) *(const char **)data = gSysDir; return true;
        case 31: if (data) *(const char **)data = gSaveDir; return true;
        case 32: { rav_info *a = (rav_info *)data; if (a) { gMaxW = a->geometry.max_width; gMaxH = a->geometry.max_height;
                   if (a->geometry.aspect_ratio > 0) gAspect = a->geometry.aspect_ratio; } return true; }
        case 35: return true;                                  // SET_CONTROLLER_INFO
        case 36: return true;                                  // SET_MEMORY_MAPS
        case 37: { rgeom *g = (rgeom *)data; if (g && g->aspect_ratio > 0) gAspect = g->aspect_ratio; return true; }
        case 38: if (data) *(const char **)data = "Moe"; return true;
        case 39: if (data) *(unsigned *)data = 0; return true; // язык: English
        default: return false;
    }
}

static void video_cb(const void *data, unsigned w, unsigned h, size_t pitch) {
    if (!data || !w || !h) return;                              // дубль кадра: оставляем прежний
    pthread_mutex_lock(&gFrameLock);
    if ((int)(w * h) > gFCap) {
        free(gFrame);
        gFCap = (int)(w * h);
        gFrame = (unsigned short *)malloc(gFCap * 2);
    }
    gFW = w; gFH = h;
    if (gPixFmt == 2) {
        for (unsigned y = 0; y < h; y++) memcpy(gFrame + y * w, (const char *)data + y * pitch, w * 2);
    } else if (gPixFmt == 1) {
        for (unsigned y = 0; y < h; y++) {
            const unsigned *s = (const unsigned *)((const char *)data + y * pitch);
            unsigned short *d = gFrame + y * w;
            for (unsigned x = 0; x < w; x++) {
                unsigned p = s[x];
                d[x] = (unsigned short)(((p >> 8) & 0xF800) | ((p >> 5) & 0x07E0) | ((p >> 3) & 0x001F));
            }
        }
    } else {
        for (unsigned y = 0; y < h; y++) {
            const unsigned short *s = (const unsigned short *)((const char *)data + y * pitch);
            unsigned short *d = gFrame + y * w;
            for (unsigned x = 0; x < w; x++) { unsigned short p = s[x]; d[x] = (unsigned short)(((p & 0x7FE0) << 1) | ((p >> 4) & 0x20) | (p & 0x1F)); }
        }
    }
    gFrameNew = 1;
    pthread_mutex_unlock(&gFrameLock);
}

static void audio_sample_cb(short l, short r) { short b[2] = { l, r }; ring_push(b, 1); }
static size_t audio_batch_cb(const short *d, size_t n) { ring_push(d, n); return n; }
static void input_poll_cb(void) {}
static short input_state_cb(unsigned port, unsigned device, unsigned index, unsigned id) {
    if (port != 0 || device != 1) return 0;                     // только джойпад первого игрока
    unsigned m = gPad | gCade;
    if (id == 256) return (short)m;                             // JOYPAD_MASK
    if (id > 15) return 0;
    return (m >> id) & 1;
}

// ---- сам объект ----
@implementation MREmu {
    NSThread *_thread;
    volatile BOOL _quit, _running, _alive, _paused;
    NSString *_gamePath, *_gameBase, *_coreName;
    NSData *_gameData;
    BOOL _hasSram;
    int _op, _opSlot;       // 1 = сохранить, 2 = загрузить
    BOOL _opOK;
    dispatch_semaphore_t _opDone;
    BOOL _reset;
    int _consoleFolderTag;
}
@synthesize running = _running, coreName = _coreName;

+ (MREmu *)shared { if (!gEmu) gEmu = [[MREmu alloc] init]; return gEmu; }
- (NSString *)error { return gErr; }
- (float)aspect { return gAspect; }
- (double)fps { return gFps; }
- (int)maxWidth { return gMaxW; }
- (int)maxHeight { return gMaxH; }
- (void)setVolume:(float)v { gVol = v; }
- (float)volume { return gVol; }
- (void)setSoundOn:(BOOL)on { gAudioOn = on; }
- (BOOL)soundOn { return gAudioOn; }
- (void)setPadMask:(unsigned)mask { gPad = mask; }
- (void)setCadeMask:(unsigned)mask { gCade = mask; }

#define LOADSYM(n, name) do { n##_f = (typeof(n##_f))dlsym(gLib, "retro_" name); if (!n##_f) { gErr = [NSString stringWithFormat:@"В ядре нет функции retro_%s", name]; return NO; } } while (0)

- (BOOL)loadLibrary:(NSString *)path {
    gLib = dlopen([path fileSystemRepresentation], RTLD_LAZY | RTLD_LOCAL);
    if (!gLib) { const char *e = dlerror(); gErr = [NSString stringWithFormat:@"Ядро не открылось: %s", e ? e : "?"]; return NO; }
    LOADSYM(set_environment, "set_environment"); LOADSYM(set_video_refresh, "set_video_refresh");
    LOADSYM(set_audio_sample, "set_audio_sample"); LOADSYM(set_audio_sample_batch, "set_audio_sample_batch");
    LOADSYM(set_input_poll, "set_input_poll"); LOADSYM(set_input_state, "set_input_state");
    LOADSYM(init, "init"); LOADSYM(deinit, "deinit"); LOADSYM(get_system_info, "get_system_info");
    LOADSYM(get_system_av_info, "get_system_av_info"); LOADSYM(reset, "reset"); LOADSYM(run, "run");
    LOADSYM(serialize_size, "serialize_size"); LOADSYM(serialize, "serialize"); LOADSYM(unserialize, "unserialize");
    LOADSYM(load_game, "load_game"); LOADSYM(unload_game, "unload_game");
    LOADSYM(get_memory_data, "get_memory_data"); LOADSYM(get_memory_size, "get_memory_size");
    return YES;
}

- (NSString *)sramPath { return [[[MRCatalog savesDir] stringByAppendingPathComponent:_gameBase] stringByAppendingString:@".srm"]; }
- (NSString *)statePath:(int)slot { return [[[MRCatalog statesDir] stringByAppendingPathComponent:_gameBase] stringByAppendingFormat:@".state%d", slot]; }

- (BOOL)startGameAtPath:(NSString *)gamePath coreId:(NSString *)cid {
    if (_running) [self stop];
    gErr = nil;
    NSString *cp = [MRCatalog pathForCore:cid];
    if (!cp) { gErr = @"Файл ядра не найден"; return NO; }
    _coreName = cid;
    _gamePath = gamePath;
    _gameBase = [[[gamePath lastPathComponent] stringByDeletingPathExtension] stringByReplacingOccurrencesOfString:@"/" withString:@"_"];
    strlcpy(gSysDir, [[MRCatalog systemDir] fileSystemRepresentation], sizeof gSysDir);
    strlcpy(gSaveDir, [[MRCatalog savesDir] fileSystemRepresentation], sizeof gSaveDir);
    strlcpy(gLibPath, [cp fileSystemRepresentation], sizeof gLibPath);
    gPixFmt = 0; gFW = gFH = 0; gFrameNew = 0; gMaxW = 512; gMaxH = 512; gAspect = 4.0f / 3.0f;
    if (![self loadLibrary:cp]) { if (gLib) { dlclose(gLib); gLib = NULL; } return NO; }

    set_environment_f(env_cb);
    init_f();
    set_video_refresh_f(video_cb);
    set_audio_sample_f(audio_sample_cb);
    set_audio_sample_batch_f(audio_batch_cb);
    set_input_poll_f(input_poll_cb);
    set_input_state_f(input_state_cb);

    rsys_info si;
    memset(&si, 0, sizeof si);
    get_system_info_f(&si);
    rgame_info gi;
    memset(&gi, 0, sizeof gi);
    gi.path = [gamePath fileSystemRepresentation];
    if (!si.need_fullpath) {
        _gameData = [NSData dataWithContentsOfFile:gamePath options:NSDataReadingMappedIfSafe error:nil];
        if (!_gameData) { gErr = @"Файл игры не читается"; deinit_f(); dlclose(gLib); gLib = NULL; return NO; }
        gi.data = [_gameData bytes]; gi.size = [_gameData length];
    }
    if (!load_game_f(&gi)) {
        gErr = [NSString stringWithFormat:@"Ядро %@ не смогло открыть эту игру. Для некоторых консолей нужен BIOS в папке system.", cid];
        deinit_f();
        dlclose(gLib); gLib = NULL; _gameData = nil;
        return NO;
    }
    rav_info av;
    memset(&av, 0, sizeof av);
    get_system_av_info_f(&av);
    gFps = av.timing.fps > 1 ? av.timing.fps : 60.0;
    gRate = av.timing.sample_rate > 8000 ? av.timing.sample_rate : 44100.0;
    gMaxW = av.geometry.max_width ? av.geometry.max_width : 512;
    gMaxH = av.geometry.max_height ? av.geometry.max_height : 512;
    gAspect = av.geometry.aspect_ratio > 0 ? av.geometry.aspect_ratio : (float)av.geometry.base_width / (float)(av.geometry.base_height ? av.geometry.base_height : 1);

    // сохранение игры (SRAM)
    void *ram = get_memory_data_f(0);
    size_t rsz = get_memory_size_f(0);
    _hasSram = (ram && rsz);
    if (_hasSram) {
        NSData *old = [NSData dataWithContentsOfFile:[self sramPath]];
        if (old && [old length] <= rsz) memcpy(ram, [old bytes], [old length]);
    }

    audio_start(gRate);
    _quit = NO; _running = YES; _op = 0; _reset = NO; _paused = NO; _alive = YES;
    _opDone = dispatch_semaphore_create(0);
    _thread = [[NSThread alloc] initWithTarget:self selector:@selector(loop) object:nil];
    [_thread setStackSize:8 * 1024 * 1024];
    [_thread setName:@"MoeRetro.emu"];
    [_thread start];
    return YES;
}

static double nowSec(void) {
    static mach_timebase_info_data_t tb;
    if (!tb.denom) mach_timebase_info(&tb);
    return (double)mach_absolute_time() * tb.numer / tb.denom / 1e9;
}

- (void)loop {
    @autoreleasepool {
        double next = nowSec();
        while (!_quit) {
            if (_paused) { usleep(20000); next = nowSec(); continue; }
            if (_reset) { reset_f(); _reset = NO; }
            if (_op) { [self doOp]; }
            int n = _fastForward ? 2 : 1;
            for (int i = 0; i < n; i++) run_f();
            next += 1.0 / gFps;                                 // при ускорении ×2: два кадра за время одного
            double t = nowSec();
            if (next > t) usleep((useconds_t)((next - t) * 1e6));
            else if (t - next > 0.2) next = t;                  // сильно отстали: не догоняем
        }
    }
    _alive = NO;
}

- (void)doOp {
    int op = _op; int slot = _opSlot;
    BOOL ok = NO;
    size_t sz = serialize_size_f();
    if (sz) {
        if (op == 1) {
            void *buf = malloc(sz);
            if (buf && serialize_f(buf, sz)) {
                NSData *d = [NSData dataWithBytesNoCopy:buf length:sz freeWhenDone:YES];
                ok = [d writeToFile:[self statePath:slot] atomically:YES];
            } else free(buf);
        } else {
            NSData *d = [NSData dataWithContentsOfFile:[self statePath:slot]];
            if (d && [d length] > 0) ok = unserialize_f([d bytes], [d length]);
        }
    }
    _opOK = ok; _op = 0;
    dispatch_semaphore_signal(_opDone);
}

- (BOOL)runOp:(int)op slot:(int)slot {
    if (!_running) return NO;
    _opSlot = slot; _op = op;
    dispatch_semaphore_wait(_opDone, dispatch_time(DISPATCH_TIME_NOW, 5LL * NSEC_PER_SEC));
    return _opOK;
}
- (BOOL)saveStateSlot:(int)slot { return [self runOp:1 slot:slot]; }
- (BOOL)loadStateSlot:(int)slot { return [self runOp:2 slot:slot]; }
- (NSDate *)stateDateSlot:(int)slot {
    NSDictionary *a = [[NSFileManager defaultManager] attributesOfItemAtPath:[self statePath:slot] error:nil];
    return [a objectForKey:NSFileModificationDate];
}
- (void)reset { _reset = YES; }
- (void)setPaused:(BOOL)p {
    if (!_running || p == _paused) return;
    _paused = p;
    if (gQueue) { if (p) AudioQueuePause(gQueue); else AudioQueueStart(gQueue, NULL); }
}
- (BOOL)paused { return _paused; }

- (void)flushSaveRam {
    if (!_running || !_hasSram) return;
    void *ram = get_memory_data_f(0);
    size_t rsz = get_memory_size_f(0);
    if (ram && rsz) [[NSData dataWithBytes:ram length:rsz] writeToFile:[self sramPath] atomically:YES];
}

- (void)teardown {
    audio_stop();
    if (gLib) {
        unload_game_f();
        deinit_f();
        dlclose(gLib);
        gLib = NULL;
    }
    _gameData = nil;
}

- (void)stop {
    if (!_running) return;
    _quit = YES;
    while (_alive) usleep(5000);
    [self flushSaveRam];
    _running = NO;
    [self teardown];
    pthread_mutex_lock(&gFrameLock);
    gFrameNew = 0; gFW = gFH = 0;
    pthread_mutex_unlock(&gFrameLock);
}

- (BOOL)lockFrame:(const unsigned short **)px width:(int *)w height:(int *)h {
    pthread_mutex_lock(&gFrameLock);
    *px = gFrame; *w = gFW; *h = gFH;
    BOOL n = gFrameNew && gFrame && gFW > 0;
    gFrameNew = 0;
    return n;
}
- (void)unlockFrame { pthread_mutex_unlock(&gFrameLock); }
@end
