#import "MCZip.h"
#include <zlib.h>
#include <stdio.h>

typedef struct { unsigned long long off, csize, usize; int method; } MCEntry;

@implementation MCZip {
    FILE *_f;
    NSLock *_lock;
    NSMutableArray *_names;
    MCEntry *_ent;          // в порядке _names
    NSUInteger _count;
}
@synthesize hasWebP = _hasWebP;

static uint16_t U16(const unsigned char *p) { return (uint16_t)(p[0] | (p[1] << 8)); }
static uint32_t U32(const unsigned char *p) { return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24); }
static uint64_t U64(const unsigned char *p) { return (uint64_t)U32(p) | ((uint64_t)U32(p + 4) << 32); }

static BOOL IsImageExt(NSString *ext) {
    static NSSet *set; static dispatch_once_t once;
    dispatch_once(&once, ^{ set = [NSSet setWithObjects:@"jpg", @"jpeg", @"png", @"gif", @"bmp", @"tif", @"tiff", nil]; });
    return [set containsObject:ext];
}

+ (MCZip *)openPath:(NSString *)path {
    MCZip *z = [[MCZip alloc] init];
    return [z loadPath:path] ? z : nil;
}

- (void)dealloc { if (_f) fclose(_f); if (_ent) free(_ent); }

- (NSArray *)names { return _names; }

- (BOOL)loadPath:(NSString *)path {
    _f = fopen([path fileSystemRepresentation], "rb");
    if (!_f) return NO;
    _lock = [[NSLock alloc] init];
    fseeko(_f, 0, SEEK_END);
    long long size = ftello(_f);
    if (size < 22) return NO;
    long long tail = size < 65557 ? size : 65557;
    unsigned char *buf = malloc((size_t)tail);
    if (!buf) return NO;
    fseeko(_f, size - tail, SEEK_SET);
    if (fread(buf, 1, (size_t)tail, _f) != (size_t)tail) { free(buf); return NO; }
    long long e = -1;
    for (long long i = tail - 22; i >= 0; i--) {
        if (buf[i] == 0x50 && buf[i + 1] == 0x4b && buf[i + 2] == 5 && buf[i + 3] == 6) { e = i; break; }
    }
    if (e < 0) { free(buf); return NO; }
    unsigned long long total = U16(buf + e + 10), cdSize = U32(buf + e + 12), cdOff = U32(buf + e + 16);
    if ((total == 0xFFFF || cdSize == 0xFFFFFFFFULL || cdOff == 0xFFFFFFFFULL) && e >= 20 &&
        buf[e - 20] == 0x50 && buf[e - 19] == 0x4b && buf[e - 18] == 6 && buf[e - 17] == 7) {   // ZIP64
        unsigned long long o64 = U64(buf + e - 20 + 8);
        unsigned char h[56];
        fseeko(_f, (off_t)o64, SEEK_SET);
        if (fread(h, 1, 56, _f) == 56 && h[0] == 0x50 && h[1] == 0x4b && h[2] == 6 && h[3] == 6) {
            total = U64(h + 32); cdSize = U64(h + 40); cdOff = U64(h + 48);
        }
    }
    free(buf);
    if (cdSize == 0 || cdSize > 64ULL * 1024 * 1024 || cdOff + cdSize > (unsigned long long)size) return NO;
    unsigned char *cd = malloc((size_t)cdSize);
    if (!cd) return NO;
    fseeko(_f, (off_t)cdOff, SEEK_SET);
    if (fread(cd, 1, (size_t)cdSize, _f) != (size_t)cdSize) { free(cd); return NO; }

    NSMutableArray *pairs = [NSMutableArray array];   // [имя, индекс записи]
    MCEntry *all = calloc((size_t)(total ? total : 1), sizeof(MCEntry));
    NSUInteger n = 0; unsigned long long p = 0;
    while (p + 46 <= cdSize && n < total && U32(cd + p) == 0x02014b50) {
        uint16_t method = U16(cd + p + 10);
        unsigned long long csz = U32(cd + p + 20), usz = U32(cd + p + 24), lho = U32(cd + p + 42);
        uint16_t nl = U16(cd + p + 28), xl = U16(cd + p + 30), cl = U16(cd + p + 32);
        if (p + 46 + nl + xl + cl > cdSize) break;
        // ZIP64: настоящие размеры лежат в дополнительном поле 0x0001
        if (csz == 0xFFFFFFFFULL || usz == 0xFFFFFFFFULL || lho == 0xFFFFFFFFULL) {
            const unsigned char *x = cd + p + 46 + nl; unsigned xr = xl;
            while (xr >= 4) {
                uint16_t id = U16(x), sz = U16(x + 2);
                if (4u + sz > xr) break;
                if (id == 1) {
                    const unsigned char *q = x + 4; unsigned qr = sz;
                    if (usz == 0xFFFFFFFFULL && qr >= 8) { usz = U64(q); q += 8; qr -= 8; }
                    if (csz == 0xFFFFFFFFULL && qr >= 8) { csz = U64(q); q += 8; qr -= 8; }
                    if (lho == 0xFFFFFFFFULL && qr >= 8) { lho = U64(q); }
                }
                x += 4 + sz; xr -= 4 + sz;
            }
        }
        NSString *name = [[NSString alloc] initWithBytes:cd + p + 46 length:nl encoding:NSUTF8StringEncoding];
        if (!name) name = [[NSString alloc] initWithBytes:cd + p + 46 length:nl encoding:NSISOLatin1StringEncoding];
        p += 46 + nl + xl + cl;
        if (!name || [name hasSuffix:@"/"] || [name hasPrefix:@"__MACOSX/"] || [[name lastPathComponent] hasPrefix:@"."]) continue;
        NSString *ext = [[name pathExtension] lowercaseString];
        if ([ext isEqualToString:@"webp"]) { _hasWebP = YES; continue; }
        if (!IsImageExt(ext)) continue;
        if (method != 0 && method != 8) continue;
        all[n].off = lho; all[n].csize = csz; all[n].usize = usz; all[n].method = method;
        [pairs addObject:[NSArray arrayWithObjects:name, [NSNumber numberWithUnsignedInteger:n], nil]];
        n++;
    }
    free(cd);
    [pairs sortUsingComparator:^NSComparisonResult(NSArray *a, NSArray *b) {
        return [[a objectAtIndex:0] compare:[b objectAtIndex:0] options:NSNumericSearch | NSCaseInsensitiveSearch];
    }];
    _count = [pairs count];
    _ent = calloc(_count ? _count : 1, sizeof(MCEntry));
    _names = [NSMutableArray arrayWithCapacity:_count];
    for (NSUInteger i = 0; i < _count; i++) {
        NSArray *pr = [pairs objectAtIndex:i];
        [_names addObject:[pr objectAtIndex:0]];
        _ent[i] = all[[[pr objectAtIndex:1] unsignedIntegerValue]];
    }
    free(all);
    return YES;      // это ZIP; пустой он или с одним WebP — решает MCBook (нужно понятное сообщение)
}

- (NSData *)dataAtIndex:(NSUInteger)i {
    if (i >= _count) return nil;
    MCEntry en = _ent[i];
    if (en.csize > 256ULL * 1024 * 1024 || en.usize > 256ULL * 1024 * 1024) return nil;
    [_lock lock];
    unsigned char lh[30];
    NSData *result = nil;
    if (fseeko(_f, (off_t)en.off, SEEK_SET) == 0 && fread(lh, 1, 30, _f) == 30 && U32(lh) == 0x04034b50) {
        off_t start = (off_t)(en.off + 30 + U16(lh + 26) + U16(lh + 28));
        NSMutableData *raw = [NSMutableData dataWithLength:(NSUInteger)en.csize];
        if (fseeko(_f, start, SEEK_SET) == 0 && fread([raw mutableBytes], 1, (size_t)en.csize, _f) == (size_t)en.csize) {
            if (en.method == 0) result = raw;
            else {
                NSMutableData *out = [NSMutableData dataWithLength:(NSUInteger)(en.usize ? en.usize : en.csize * 4)];
                z_stream zs; memset(&zs, 0, sizeof(zs));
                if (inflateInit2(&zs, -MAX_WBITS) == Z_OK) {
                    zs.next_in = [raw mutableBytes]; zs.avail_in = (uInt)en.csize;
                    zs.next_out = [out mutableBytes]; zs.avail_out = (uInt)[out length];
                    int rc = inflate(&zs, Z_FINISH);
                    if (rc == Z_STREAM_END || rc == Z_OK || rc == Z_BUF_ERROR) { [out setLength:zs.total_out]; if (zs.total_out > 0) result = out; }
                    inflateEnd(&zs);
                }
            }
        }
    }
    [_lock unlock];
    return result;
}

@end
