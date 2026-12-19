#import "MCBook.h"
#import "MCZip.h"
#import <ImageIO/ImageIO.h>

@implementation MCBook {
    MCZip *_zip;
    CGPDFDocumentRef _pdf;
    NSArray *_files;           // для папки: полные пути страниц
    NSInteger _count;
    NSMutableDictionary *_sizes;
    NSLock *_lock;
    BOOL _opened;
}
@synthesize path = _path, relPath = _relPath, title = _title, series = _series, kind = _kind, size = _size, mtime = _mtime, error = _error;

- (id)init { if ((self = [super init])) { _sizes = [NSMutableDictionary dictionary]; _lock = [[NSLock alloc] init]; } return self; }
- (void)dealloc { if (_pdf) CGPDFDocumentRelease(_pdf); }

- (BOOL)open {
    [_lock lock];
    BOOL ok = [self openLocked];
    [_lock unlock];
    return ok;
}

- (BOOL)openLocked {
    if (_opened) return _count > 0;
    _opened = YES; _count = 0; _error = nil;
    if (_kind == MCBookPDF) {
        NSURL *u = [NSURL fileURLWithPath:_path];
        _pdf = CGPDFDocumentCreateWithURL((__bridge CFURLRef)u);
        if (!_pdf) { _error = @"Не удалось открыть PDF"; return NO; }
        if (CGPDFDocumentIsEncrypted(_pdf) && !CGPDFDocumentIsUnlocked(_pdf)) {
            if (!CGPDFDocumentUnlockWithPassword(_pdf, "")) { _error = @"PDF защищён паролем"; CGPDFDocumentRelease(_pdf); _pdf = NULL; return NO; }
        }
        _count = (NSInteger)CGPDFDocumentGetNumberOfPages(_pdf);
        if (_count <= 0) _error = @"В PDF нет страниц";
    } else if (_kind == MCBookDir) {
        NSMutableArray *a = [NSMutableArray array];
        NSArray *names = [[NSFileManager defaultManager] contentsOfDirectoryAtPath:_path error:nil];
        NSSet *ok = [NSSet setWithObjects:@"jpg", @"jpeg", @"png", @"gif", @"bmp", @"tif", @"tiff", nil];
        for (NSString *n in names) if (![n hasPrefix:@"."] && [ok containsObject:[[n pathExtension] lowercaseString]]) [a addObject:n];
        [a sortUsingComparator:^NSComparisonResult(NSString *x, NSString *y) { return [x compare:y options:NSNumericSearch | NSCaseInsensitiveSearch]; }];
        NSMutableArray *full = [NSMutableArray array];
        for (NSString *n in a) [full addObject:[_path stringByAppendingPathComponent:n]];
        _files = full; _count = (NSInteger)[full count];
        if (_count == 0) _error = @"В папке нет картинок JPEG или PNG";
    } else {
        _zip = [MCZip openPath:_path];
        if (!_zip) { _error = @"Файл не открывается как CBZ (повреждён или другой формат)"; return NO; }
        _count = (NSInteger)[[_zip names] count];
        if (_count == 0) _error = _zip.hasWebP ? @"Страницы в формате WebP: iOS 5 их не открывает" : @"В архиве нет страниц";
    }
    return _count > 0;
}

- (NSInteger)pageCount { return _opened ? _count : 0; }

- (void)close {
    [_lock lock];
    if (_pdf) { CGPDFDocumentRelease(_pdf); _pdf = NULL; }
    _zip = nil; _files = nil; _opened = NO; _count = 0;
    [_lock unlock];
}

- (NSData *)dataForPage:(NSInteger)i {
    if (_kind == MCBookDir) return [NSData dataWithContentsOfFile:[_files objectAtIndex:(NSUInteger)i] options:NSDataReadingMappedIfSafe error:nil];
    return [_zip dataAtIndex:(NSUInteger)i];
}

- (CGSize)sizeOfPage:(NSInteger)i {
    if (i < 0 || i >= _count) return CGSizeZero;
    NSNumber *key = [NSNumber numberWithInteger:i];
    [_lock lock];
    NSValue *cached = [_sizes objectForKey:key];
    [_lock unlock];
    if (cached) return [cached CGSizeValue];
    CGSize sz = CGSizeMake(1, 1.4f);
    if (_kind == MCBookPDF) {
        [_lock lock];
        CGPDFPageRef pg = _pdf ? CGPDFDocumentGetPage(_pdf, (size_t)i + 1) : NULL;
        if (pg) {
            CGRect r = CGPDFPageGetBoxRect(pg, kCGPDFCropBox);
            int rot = CGPDFPageGetRotationAngle(pg);
            sz = (rot == 90 || rot == 270) ? CGSizeMake(r.size.height, r.size.width) : r.size;
        }
        [_lock unlock];
    } else {
        NSData *d = [self dataForPage:i];
        CGImageSourceRef src = d ? CGImageSourceCreateWithData((__bridge CFDataRef)d, NULL) : NULL;
        if (src) {
            CFDictionaryRef pr = CGImageSourceCopyPropertiesAtIndex(src, 0, NULL);
            if (pr) {
                NSDictionary *p = (__bridge NSDictionary *)pr;
                float w = [[p objectForKey:(id)kCGImagePropertyPixelWidth] floatValue], h = [[p objectForKey:(id)kCGImagePropertyPixelHeight] floatValue];
                int o = [[p objectForKey:(id)kCGImagePropertyOrientation] intValue];
                if (w > 0 && h > 0) sz = (o >= 5 && o <= 8) ? CGSizeMake(h, w) : CGSizeMake(w, h);
                CFRelease(pr);
            }
            CFRelease(src);
        }
    }
    [_lock lock]; [_sizes setObject:[NSValue valueWithCGSize:sz] forKey:key]; [_lock unlock];
    return sz;
}

+ (UIImage *)decodeData:(NSData *)d maxPixel:(CGFloat)px {
    if (!d) return nil;
    CGImageSourceRef src = CGImageSourceCreateWithData((__bridge CFDataRef)d, NULL);
    if (!src) return nil;
    CGImageRef cg = NULL;
    CFDictionaryRef pr = CGImageSourceCopyPropertiesAtIndex(src, 0, NULL);
    float w = 0, h = 0;
    if (pr) {
        NSDictionary *p = (__bridge NSDictionary *)pr;
        w = [[p objectForKey:(id)kCGImagePropertyPixelWidth] floatValue]; h = [[p objectForKey:(id)kCGImagePropertyPixelHeight] floatValue];
        CFRelease(pr);
    }
    BOOL big = (px > 0 && MAX(w, h) > px + 0.5f) || (w <= 0);
    if (big) {
        NSDictionary *opt = [NSDictionary dictionaryWithObjectsAndKeys:
            (id)kCFBooleanTrue, (id)kCGImageSourceCreateThumbnailFromImageAlways,
            (id)kCFBooleanTrue, (id)kCGImageSourceCreateThumbnailWithTransform,
            [NSNumber numberWithFloat:(float)(px > 0 ? px : 2048)], (id)kCGImageSourceThumbnailMaxPixelSize, nil];
        cg = CGImageSourceCreateThumbnailAtIndex(src, 0, (__bridge CFDictionaryRef)opt);
        CFRelease(src);
        if (!cg) return nil;
        UIImage *im = [UIImage imageWithCGImage:cg]; CGImageRelease(cg);
        return im;
    }
    // маленькая картинка: разворачиваем в готовый битмап здесь (в фоне), чтобы главный поток не тормозил
    NSDictionary *o2 = [NSDictionary dictionaryWithObjectsAndKeys:(id)kCFBooleanTrue, (id)kCGImageSourceCreateThumbnailFromImageAlways,
                        (id)kCFBooleanTrue, (id)kCGImageSourceCreateThumbnailWithTransform,
                        [NSNumber numberWithFloat:(float)MAX(w, h)], (id)kCGImageSourceThumbnailMaxPixelSize, nil];
    cg = CGImageSourceCreateThumbnailAtIndex(src, 0, (__bridge CFDictionaryRef)o2);
    CFRelease(src);
    if (!cg) return nil;
    UIImage *im = [UIImage imageWithCGImage:cg]; CGImageRelease(cg);
    return im;
}

- (UIImage *)renderPDFPage:(NSInteger)i maxPixel:(CGFloat)px {
    [_lock lock];
    CGPDFPageRef pg = _pdf ? CGPDFDocumentGetPage(_pdf, (size_t)i + 1) : NULL;
    UIImage *out = nil;
    if (pg) {
        CGRect r = CGPDFPageGetBoxRect(pg, kCGPDFCropBox);
        int rot = CGPDFPageGetRotationAngle(pg);
        CGSize nat = (rot == 90 || rot == 270) ? CGSizeMake(r.size.height, r.size.width) : r.size;
        if (nat.width < 1 || nat.height < 1) nat = CGSizeMake(612, 792);
        CGFloat sc = px / MAX(nat.width, nat.height);
        CGSize ts = CGSizeMake(floorf(nat.width * sc), floorf(nat.height * sc));
        UIGraphicsBeginImageContextWithOptions(ts, YES, 1.0f);
        CGContextRef g = UIGraphicsGetCurrentContext();
        [[UIColor whiteColor] set]; CGContextFillRect(g, CGRectMake(0, 0, ts.width, ts.height));
        CGContextTranslateCTM(g, 0, ts.height); CGContextScaleCTM(g, 1, -1);
        CGContextConcatCTM(g, CGPDFPageGetDrawingTransform(pg, kCGPDFCropBox, CGRectMake(0, 0, ts.width, ts.height), 0, true));
        CGContextSetInterpolationQuality(g, kCGInterpolationHigh);
        CGContextDrawPDFPage(g, pg);
        out = UIGraphicsGetImageFromCurrentImageContext();
        UIGraphicsEndImageContext();
    }
    [_lock unlock];
    return out;
}

- (UIImage *)imageForPage:(NSInteger)i maxPixel:(CGFloat)px {
    if (i < 0 || i >= _count) return nil;
    if (_kind == MCBookPDF) return [self renderPDFPage:i maxPixel:px];
    return [MCBook decodeData:[self dataForPage:i] maxPixel:px];
}

@end
