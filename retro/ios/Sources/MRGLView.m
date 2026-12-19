#import "MRGLView.h"
#import "MREmu.h"
#import <QuartzCore/QuartzCore.h>
#import <OpenGLES/ES1/gl.h>
#import <OpenGLES/ES1/glext.h>

@implementation MRGLView {
    EAGLContext *_ctx;
    GLuint _fb, _rb, _tex;
    GLint _bw, _bh;
    int _texW, _texH;
    int _fw, _fh;
    CADisplayLink *_link;
    BOOL _needsLayout;
    float _aspect;
    BOOL _needsRedraw;
}
@synthesize smooth = _smooth;

+ (Class)layerClass { return [CAEAGLLayer class]; }

- (id)initWithFrame:(CGRect)f {
    if ((self = [super initWithFrame:f])) {
        CAEAGLLayer *l = (CAEAGLLayer *)self.layer;
        l.opaque = YES;
        l.drawableProperties = [NSDictionary dictionaryWithObjectsAndKeys:
            [NSNumber numberWithBool:NO], kEAGLDrawablePropertyRetainedBacking,
            kEAGLColorFormatRGB565, kEAGLDrawablePropertyColorFormat, nil];
        _ctx = [[EAGLContext alloc] initWithAPI:kEAGLRenderingAPIOpenGLES1];
        [EAGLContext setCurrentContext:_ctx];
        glGenFramebuffersOES(1, &_fb);
        glGenRenderbuffersOES(1, &_rb);
        glBindFramebufferOES(GL_FRAMEBUFFER_OES, _fb);
        glBindRenderbufferOES(GL_RENDERBUFFER_OES, _rb);
        glFramebufferRenderbufferOES(GL_FRAMEBUFFER_OES, GL_COLOR_ATTACHMENT0_OES, GL_RENDERBUFFER_OES, _rb);
        glGenTextures(1, &_tex);
        glDisable(GL_DEPTH_TEST); glDisable(GL_BLEND); glDisable(GL_DITHER);
        glEnable(GL_TEXTURE_2D);
        glEnableClientState(GL_VERTEX_ARRAY);
        glEnableClientState(GL_TEXTURE_COORD_ARRAY);
        _needsLayout = YES;
        _smooth = YES;
        self.backgroundColor = [UIColor blackColor];
        self.contentScaleFactor = 1.0;
    }
    return self;
}

- (void)dealloc {
    [self stopDisplay];
    [EAGLContext setCurrentContext:_ctx];
    glDeleteTextures(1, &_tex);
    glDeleteRenderbuffersOES(1, &_rb);
    glDeleteFramebuffersOES(1, &_fb);
    [EAGLContext setCurrentContext:nil];
}

- (void)layoutSubviews { _needsLayout = YES; _needsRedraw = YES; }

- (void)startDisplay {
    if (_link) return;
    _link = [CADisplayLink displayLinkWithTarget:self selector:@selector(tick)];
    [_link addToRunLoop:[NSRunLoop mainRunLoop] forMode:NSRunLoopCommonModes];
}
- (void)stopDisplay { [_link invalidate]; _link = nil; }

static int pot(int v) { int p = 64; while (p < v) p <<= 1; return p; }

- (void)allocTextureForW:(int)w h:(int)h {
    int tw = pot(MAX(w, [[MREmu shared] maxWidth])), th = pot(MAX(h, [[MREmu shared] maxHeight]));
    if (tw > 2048) tw = 2048;
    if (th > 2048) th = 2048;
    if (tw == _texW && th == _texH) return;
    _texW = tw; _texH = th;
    glBindTexture(GL_TEXTURE_2D, _tex);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, tw, th, 0, GL_RGB, GL_UNSIGNED_SHORT_5_6_5, NULL);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
}

- (void)tick {
    [EAGLContext setCurrentContext:_ctx];
    if (_needsLayout) {
        glBindRenderbufferOES(GL_RENDERBUFFER_OES, _rb);
        [_ctx renderbufferStorage:GL_RENDERBUFFER_OES fromDrawable:(CAEAGLLayer *)self.layer];
        glGetRenderbufferParameterivOES(GL_RENDERBUFFER_OES, GL_RENDERBUFFER_WIDTH_OES, &_bw);
        glGetRenderbufferParameterivOES(GL_RENDERBUFFER_OES, GL_RENDERBUFFER_HEIGHT_OES, &_bh);
        _needsLayout = NO;
    }
    const unsigned short *px; int w, h;
    BOOL fresh = [[MREmu shared] lockFrame:&px width:&w height:&h];
    if (fresh) {
        [self allocTextureForW:w h:h];
        if (w <= _texW && h <= _texH) {
            glBindTexture(GL_TEXTURE_2D, _tex);
            glPixelStorei(GL_UNPACK_ALIGNMENT, 2);
            glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, w, h, GL_RGB, GL_UNSIGNED_SHORT_5_6_5, px);
            _fw = w; _fh = h;
        }
    }
    [[MREmu shared] unlockFrame];
    if (!fresh && _fw == 0) return;       // ещё нечего показывать
    if (!fresh && !_needsRedraw) return;  // нового кадра нет — экран не трогаем
    _needsRedraw = NO;

    glBindFramebufferOES(GL_FRAMEBUFFER_OES, _fb);
    glViewport(0, 0, _bw, _bh);
    glClearColor(0, 0, 0, 1);
    glClear(GL_COLOR_BUFFER_BIT);
    glMatrixMode(GL_PROJECTION); glLoadIdentity();
    glOrthof(0, _bw, _bh, 0, -1, 1);
    glMatrixMode(GL_MODELVIEW); glLoadIdentity();

    float asp = [[MREmu shared] aspect];
    if (asp < 0.2f || asp > 5.0f) asp = (float)_fw / (float)_fh;
    float dw = _bw, dh = _bw / asp;
    if (dh > _bh) { dh = _bh; dw = _bh * asp; }
    float x0 = (_bw - dw) / 2, y0 = (_bh - dh) / 2;
    GLfloat v[8] = { x0, y0, x0 + dw, y0, x0, y0 + dh, x0 + dw, y0 + dh };
    float u = (float)_fw / _texW, t = (float)_fh / _texH;
    GLfloat c[8] = { 0, 0, u, 0, 0, t, u, t };
    glBindTexture(GL_TEXTURE_2D, _tex);
    GLint f = _smooth ? GL_LINEAR : GL_NEAREST;
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, f);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, f);
    glVertexPointer(2, GL_FLOAT, 0, v);
    glTexCoordPointer(2, GL_FLOAT, 0, c);
    glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    glBindRenderbufferOES(GL_RENDERBUFFER_OES, _rb);
    [_ctx presentRenderbuffer:GL_RENDERBUFFER_OES];
}
@end
