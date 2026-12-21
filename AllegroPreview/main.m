#import <UIKit/UIKit.h>
#import <QuartzCore/QuartzCore.h>
#define R CGRectMake
#define INK 0x29342f
#define SUB 0x766854
#define PAPER 0xf6edda
#define GOLD 0xeac589
#define RED 0x8c382c
#define TEAL 0x164946
#define WHITE 0xfff8e9
#define LINE 0xd2c2a6
#define LEFT 0
#define MID 1
#define RIGHT 2
static UIColor *color(int c){return [UIColor colorWithRed:(c>>16)/255. green:((c>>8)&255)/255. blue:(c&255)/255. alpha:1];}
static void box(CGRect r,int c,int radius){
 [color(c) setFill];[[UIBezierPath bezierPathWithRoundedRect:r cornerRadius:radius] fill];
}
static void rim(CGRect r,int c,int radius){
 [color(c) setStroke];[[UIBezierPath bezierPathWithRoundedRect:r cornerRadius:radius] stroke];
}
static void grad(CGRect r,int a,int b,int rad){
 CGContextRef ctx=UIGraphicsGetCurrentContext();CGContextSaveGState(ctx);
 [[UIBezierPath bezierPathWithRoundedRect:r cornerRadius:rad] addClip];
 CGColorSpaceRef sp=CGColorSpaceCreateDeviceRGB();
 CGGradientRef g=CGGradientCreateWithColors(sp,(__bridge CFArrayRef)@[(id)color(a).CGColor,(id)color(b).CGColor],NULL);
 CGContextDrawLinearGradient(ctx,g,r.origin,CGPointMake(r.origin.x,CGRectGetMaxY(r)),0);
 CGGradientRelease(g);CGColorSpaceRelease(sp);CGContextRestoreGState(ctx);
}
static void tx(NSString *s,CGFloat x,CGFloat y,CGFloat w,CGFloat h,CGFloat size,int c,int font,int align){
 UIFont *f=font==0?[UIFont systemFontOfSize:size]:font==1?[UIFont boldSystemFontOfSize:size]:[UIFont fontWithName:font==2?@"Baskerville":font==3?@"Baskerville-Italic":@"Baskerville-Bold" size:size];
 if(!f)f=[UIFont systemFontOfSize:size];
 while(size>10 && [s sizeWithAttributes:@{NSFontAttributeName:f}].width>w)f=[f fontWithSize:--size];
 NSMutableParagraphStyle *p=[NSMutableParagraphStyle new];p.alignment=align;p.lineBreakMode=NSLineBreakByTruncatingTail;
 [s drawInRect:R(x,y+floor((h-f.lineHeight)/2),w,f.lineHeight+3) withAttributes:@{NSFontAttributeName:f,NSForegroundColorAttributeName:color(c),NSParagraphStyleAttributeName:p}];
}
static void portrait(NSString *n,int x,int y,int d){
 CGContextRef ctx=UIGraphicsGetCurrentContext();CGRect r=R(x,y,d,d);
 box(CGRectInset(r,-4,-4),0x9c7848,d/2.+4);box(CGRectInset(r,-3,-3),GOLD,d/2.+3);
 CGContextSaveGState(ctx);[[UIBezierPath bezierPathWithOvalInRect:r] addClip];UIImage *im=[UIImage imageNamed:[n stringByAppendingString:@".png"]];
 CGFloat h=d*im.size.height/im.size.width;[im drawInRect:R(x,y-(h-d)*.25,d,h)];CGContextRestoreGState(ctx);rim(r,0x44352b,d/2);
}
static void line(int x,int y,int w){box(R(x,y,w,1),LINE,0);box(R(x,y+1,w,1),WHITE,0);}
static void card(int x,int y,int w,int h){box(R(x,y+3,w,h),0xcbbb9f,10);grad(R(x,y,w,h),0xfffaeb,0xf6ecd6,10);rim(R(x,y,w,h),0xc9b797,10);}
static void pill(NSString *s,int x,int y,int w,int h,int type){
 int a[]={0xfffdf3,0x34716a,0xab4d3a,0xf6da9e,0x466562},b[]={0xe2d3b8,0x123c3c,0x78281e,0xcea468,0x173737};
 grad(R(x,y,w,h),a[type],b[type],7);rim(R(x,y,w,h),type==0?0xbba682:type==3?0xbb904e:0x192f2b,7);
 tx(s,x+7,y,w-14,h,16,type==0||type==3?INK:WHITE,1,MID);
}
static void tag(NSString*s,int x,int y,int w){tx(s,x,y,w,23,12,RED,1,LEFT);}
static void meter(int x,int y,int w,int n){box(R(x,y,w,8),0xd8ccb6,4);grad(R(x,y,w*n/100,8),0x528c80,TEAL,4);}
static void segments(NSArray *s,int x,int y,int w,int k){
 int u=w/(int)s.count;for(int i=0;i<s.count;i++)pill(s[i],x+i*u,y,u-4,44,i==k?1:0);
}
static void head(NSString *title,NSString *sub){
 grad(R(0,0,1024,768),0xf7efdd,0xe7d9bc,0);
 CGContextRef c=UIGraphicsGetCurrentContext();CGContextSetAlpha(c,.032);
 for(int i=0;i<768;i+=3)box(R(0,i,1024,1),0x8d724e,0);
 for(int i=0;i<1024;i+=4)box(R(i,0,1,768),WHITE,0);CGContextSetAlpha(c,1);
 grad(R(0,0,1024,76),0x284f4c,0x0a2829,0);
 for(int j=6;j<1024;j+=8)box(R(j,69,4,1),0xb69765,0);
 box(R(0,76,1024,2),0xc6a064,0);
 tx(@"Allegro",28,1,143,64,38,GOLD,3,LEFT);box(R(174,16,1,36),0x618079,0);
 tx(title,198,1,485,65,30,WHITE,2,LEFT);tx(sub,678,2,318,62,15,GOLD,1,RIGHT);
}
static void foot(int k){
 grad(R(0,694,1024,74),0x264746,0x0d292a,0);box(R(0,693,1024,2),0xb88c51,0);
 NSArray *names=@[@"Произведения",@"Кампании",@"Гостиная",@"Студия",@"Режимы",@"Профиль",@"Настройки"];
 NSArray *icons=@[@"♫",@"⚑",@"♬",@"✎",@"♜",@"★",@"⚙"];
 for(int i=0;i<7;i++){int x=1+i*146;if(i==k){grad(R(x,696,146,72),0x0d2829,0x1b3737,0);box(R(x+9,695,128,3),GOLD,1);}
 int hue=i==k?GOLD:0xd1d9cd;tx(icons[i],x,697,146,38,25,hue,0,MID);tx(names[i],x,733,146,26,13,hue,1,MID);}
}
static void song(int x,int y,int w,NSString *n,NSString *sub,NSString *tail,BOOL on){
 if(on)grad(R(x,y,w,64),0x33675f,0x174240,5);else line(x,y+63,w);
 tx(n,x+17,y+5,w-115,30,19,on?WHITE:INK,1,LEFT);tx(sub,x+17,y+34,w-65,22,14,on?0xc4d9d2:SUB,0,LEFT);
 tx(tail,x+w-100,y,82,64,17,on?GOLD:RED,1,RIGHT);
}
static void library(void){
 head(@"Произведения",@"228 пьес    /    32 композитора");
 card(24,99,533,568);pill(@"⌕    Поиск по названию",42,117,320,44,0);pill(@"♥   Избранное",374,117,165,44,0);
 NSArray *p=@[@"bach",@"beethoven",@"chopin",@"mozart",@"vivaldi",@"debussy"];
 NSArray *n=@[@"Бах",@"Бетховен",@"Шопен",@"Моцарт",@"Вивальди",@"Дебюсси"];
 for(int i=0;i<6;i++){int x=49+84*i;portrait(p[i],x+3,184,56);tx(n[i],x-10,248,84,23,13,i==2?RED:SUB,1,MID);}
 box(R(216,275,70,3),RED,1);
 NSArray *titles=@[@"Ноктюрн № 2",@"Революционный этюд",@"Этюд на чёрных клавишах",@"Фантазия-экспромт",@"Вальс до-диез минор"];
 NSArray *op=@[@"Op. 9 № 2    ·    Ми-бемоль мажор",@"Op. 10 № 12    ·    До минор",@"Op. 10 № 5    ·    Соль-бемоль мажор",@"Op. 66    ·    До-диез минор",@"Op. 64 № 2    ·    До-диез минор"];
 for(int i=0;i<5;i++)song(39,296+i*69,503,titles[i],op[i],(@[@"★★★",@"★★☆",@"★☆☆",@"☆☆☆",@"★★☆"])[i],i==0);
 card(578,99,422,568);portrait(@"chopin",740,128,98);
 tx(@"Фредерик Шопен",596,242,386,32,21,SUB,3,MID);tx(@"Ноктюрн № 2",595,275,388,48,37,INK,2,MID);
 line(608,339,362);tag(@"СЛОЖНОСТЬ",606,355,300);segments(@[@"Лайт",@"Нормал",@"Техника"],606,385,370,1);
 tag(@"СКОРОСТЬ",606,444,320);segments(@[@"Медленно",@"Обычно",@"Быстро"],606,473,370,1);
 pill(@"▶   Слушать",606,533,171,44,0);pill(@"Практика",788,533,184,44,0);pill(@"Играть",606,594,366,51,2);foot(0);
}
static void lounge(void){
 head(@"Музыкальная гостиная",@"Grand Piano    /    178 записей");
 card(24,100,405,566);grad(R(40,116,373,268),0x28544e,0x0d292a,8);
 for(int i=0;i<5;i++)box(R(56,187+i*11,340,1),0x48675b,0);
 portrait(@"bach",164,142,124);tx(@"Менуэт",50,284,353,44,34,WHITE,2,MID);tx(@"И. С. Бах    ·    BWV Anh. 114",56,329,341,31,18,GOLD,3,MID);
 meter(57,422,338,34);box(R(164,417,18,18),TEAL,9);tx(@"0:26",57,436,77,24,13,SUB,1,LEFT);tx(@"1:16",325,436,70,24,13,SUB,1,RIGHT);
 pill(@"◀◀",65,477,77,53,0);pill(@"Ⅱ   Пауза",154,477,143,53,1);pill(@"▶▶",310,477,77,53,0);
 pill(@"Повтор",48,565,151,49,0);pill(@"Wi-Fi  ·  Hub",211,565,194,49,2);
 tx(@"На устройстве   ·   MP3 и OGG",45,623,365,26,14,SUB,0,MID);
 card(450,100,550,566);tag(@"ИГРОВОЕ ПОЛЕ",474,119,250);
 NSArray *types=@[@"Орех",@"Ноктюрн",@"Мрамор",@"Малахит",@"Бордо"];int cols[]={0x80543a,0x2d4562,0xb1a68e,0x1f5c4e,0x802c3f};
 for(int i=0;i<5;i++){int x=474+i*102;grad(R(x,153,92,52),cols[i],0x172023,6);if(!i)rim(R(x-2,151,96,56),RED,8);tx(types[i],x,154,92,50,14,WHITE,1,MID);}
 tx(@"Лёгкая графика",474,218,300,42,18,INK,1,LEFT);pill(@"Вкл.",881,218,91,42,1);line(472,276,506);
 tx(@"Сейчас в очереди",474,291,340,40,26,INK,2,LEFT);tx(@"Все записи  ›",818,291,153,40,15,RED,1,RIGHT);
 NSArray *songs=@[@"Менуэт",@"Турецкий марш",@"Времена года. Весна",@"Лунная соната",@"Лунный свет"];
 for(int i=0;i<5;i++)song(466,334+i*64,518,songs[i],(@[@"Иоганн Себастьян Бах",@"Вольфганг Амадей Моцарт",@"Антонио Вивальди",@"Людвиг ван Бетховен",@"Клод Дебюсси"])[i],(@[@"Ⅱ",@"2:41",@"3:12",@"5:58",@"4:37"])[i],i==0);foot(2);
}
static void wifi(void){
 head(@"Передача музыки",@"‹    Музыкальная гостиная");
 card(35,113,954,549);tag(@"ПОДКЛЮЧЕНИЕ К HUB",69,143,390);
 tx(@"Музыка с компьютера",68,173,540,56,38,INK,2,LEFT);
 NSArray *a=@[@"Откройте Hub на компьютере",@"Сверьте отпечаток на экранах",@"Введите код из Hub"];
 NSArray *b=@[@"В разделе «Телефон» нажмите «Найти устройства».",@"Оба устройства должны быть в одной сети Wi-Fi.",@"Подтвердите подключение на iPad."];
 for(int i=0;i<3;i++){int y=260+i*94;box(R(69,y+5,42,42),TEAL,21);tx([@(i+1) stringValue],69,y+5,42,42,20,GOLD,1,MID);tx(a[i],127,y,416,28,18,INK,1,LEFT);tx(b[i],127,y+28,419,27,15,SUB,0,LEFT);}
 grad(R(559,148,394,388),0x27544e,0x0a2828,12);rim(R(567,156,378,372),0x947c50,9);
 tx(@"Код подключения",578,183,356,40,28,WHITE,2,MID);tx(@"Пример    ·    A6D2  14BF  920C",581,231,350,30,16,GOLD,0,MID);
 for(int i=0;i<6;i++){int x=597+i*52+(i>2?12:0);box(R(x,286,44,63),PAPER,6);tx([@"482716" substringWithRange:NSMakeRange(i,1)],x,286,44,63,32,INK,1,MID);}
 pill(@"Подключить",598,382,315,52,3);tx(@"Забыть компьютер",592,454,327,36,16,WHITE,1,MID);
 line(69,565,880);tx(@"ZIP   ·   Записи Баха",69,582,505,42,20,INK,1,LEFT);meter(481,603,342,62);tx(@"62 %",841,581,99,46,20,TEAL,1,RIGHT);foot(2);
}
// SCENES
static NSArray *names(void){return @[@"01-Library",@"02-Lounge",@"03-Hub"];}
@interface Page:UIView
@property(nonatomic) NSInteger page;
@end
@implementation Page
-(void)drawRect:(CGRect)rect{
 switch(self.page){case 0:library();break;case 1:lounge();break;case 2:wifi();break;/*CASES*/}
}
-(void)touchesEnded:(NSSet *)touches withEvent:(UIEvent *)event{
 CGPoint p=[[touches anyObject] locationInView:self];int n=(int)names().count;
 self.page=(self.page+(p.x<230?n-1:1))%n;[self setNeedsDisplay];
}
@end
@interface App:UIResponder<UIApplicationDelegate>
@property(nonatomic,strong) UIWindow *window;
@property(nonatomic,strong) Page *view;
@end
@implementation App
-(BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options{
 self.window=[[UIWindow alloc]initWithFrame:UIScreen.mainScreen.bounds];UIViewController *vc=[UIViewController new];
 vc.view.backgroundColor=color(0x0a2224);self.window.rootViewController=vc;
 self.view=[[Page alloc]initWithFrame:R(0,0,1024,768)];self.view.contentMode=UIViewContentModeRedraw;
 [vc.view addSubview:self.view];[self.window makeKeyAndVisible];[self performSelector:@selector(start) withObject:nil afterDelay:.6];return YES;
}
-(void)start{
 Page *v=self.view;CGRect b=v.superview.bounds;
 v.center=CGPointMake(CGRectGetMidX(b),CGRectGetMidY(b));CGFloat k=MIN(b.size.width/1024.,b.size.height/768.);
 if([[NSProcessInfo processInfo].arguments containsObject:@"--capture"]){
 NSString *dir=[NSHomeDirectory() stringByAppendingPathComponent:@"Documents"];
 for(int i=0;i<names().count;i++){@autoreleasepool{
 v.page=i;[v setNeedsDisplay];[v.layer displayIfNeeded];UIGraphicsBeginImageContextWithOptions(v.bounds.size,YES,1);
 [v.layer renderInContext:UIGraphicsGetCurrentContext()];UIImage *im=UIGraphicsGetImageFromCurrentImageContext();UIGraphicsEndImageContext();
 NSString *dest=[dir stringByAppendingPathComponent:[names()[i] stringByAppendingString:@".png"]];
 if(![UIImagePNGRepresentation(im) writeToFile:dest atomically:YES])return;
 }}
 [@"OK" writeToFile:[dir stringByAppendingPathComponent:@"ready"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];v.page=0;[v setNeedsDisplay];
 }
 v.transform=CGAffineTransformMakeScale(k,k);
}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass([App class]));}}
