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
 card(24,99,533,568);pill(@"Поиск по названию",42,117,320,44,0);pill(@"♥   Избранное",374,117,165,44,0);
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
 line(69,565,880);tx(@"Поддерживаются ZIP-архивы с музыкой MP3 и OGG.",69,582,815,42,17,SUB,0,LEFT);foot(2);
}
static void pageTitle(NSString *title,NSString *sub,NSString *kicker){
 tag(kicker,52,130,510);tx(title,51,157,541,55,38,INK,2,LEFT);tx(sub,53,212,544,33,17,SUB,0,LEFT);
}
static void heading(NSString*s,int x,int y,int w){tx(s,x,y,w,42,27,INK,2,LEFT);}
static void row(NSString*t,NSString*value,int x,int y,int w){
 tx(t,x,y,w*.62,52,17,INK,1,LEFT);tx(value,x+w*.62,y,w*.38,52,16,TEAL,1,RIGHT);line(x,y+52,w);
}
static NSString*num(int i){return [NSString stringWithFormat:@"%02d",i];}
static void campaign(void){
 head(@"Кампании",@"Барокко    /    50 этапов");card(24,100,976,566);
 pageTitle(@"От менуэта до фуги",@"Глава II    ·    Бах и его современники",@"КАМПАНИЯ    /    12 ИЗ 50");
 segments(@[@"Лайт",@"Нормал",@"Техника"],597,149,380,1);meter(52,261,915,24);
 for(int j=0;j<20;j++){int x=52+(j%10)*92,y=296+(j/10)*88;int state=j<12?1:j==12?2:0;
 grad(R(x,y,79,73),state==1?0x37665e:state?0xb35342:0xeee5d1,state==1?0x143d39:state?0x802e24:0xddd0b9,7);
 tx(num(j+1),x,y+4,79,39,25,state?WHITE:SUB,4,MID);tx(j<12?(j%3?@"★★★":@"★★☆"):j==12?@"Играть":@"—",x,y+39,79,25,14,state?GOLD:SUB,1,MID);}
 line(52,489,915);portrait(@"vivaldi",62,519,91);
 tx(@"13    ·    Времена года. Весна",180,515,552,49,29,INK,2,LEFT);tx(@"Антонио Вивальди    /    Сыграйте с точностью от 80 %",181,565,525,32,17,SUB,0,LEFT);
 pill(@"Начать этап",751,535,215,54,2);foot(1);
}
static void waves(int x,int y,int w,int height,int count){
 for(int i=0;i<count;i++){int u=i*w/count,hh=height*(.15+.52*fabs(sin(i*.24))+.25*cos(i*.83));hh=MAX(4,hh);
 box(R(x+u,y+(height-hh)/2,MAX(2,w/count-2),hh),i<count*.23||i>count*.76?0x68807b:GOLD,2);}
}
static void practice(void){
 head(@"Практика фрагмента",@"Шопен    /    Ноктюрн № 2");card(24,100,976,566);
 tag(@"ФРАГМЕНТ   A — B",55,125,360);heading(@"Повтор сложного места",54,149,555);pill(@"Слушать",776,130,192,50,0);
 grad(R(54,216,914,167),0x234f4a,0x112e30,9);waves(74,246,874,101,145);
 for(int i=0;i<2;i++){int x=i?738:275;box(R(x,221,3,155),GOLD,1);pill(i?@"B":@"A",x-20,217,44,34,3);}
 tx(@"0:00",75,348,156,26,14,WHITE,1,LEFT);tx(@"4:20",778,348,165,26,14,WHITE,1,RIGHT);
 tag(@"НАЧАЛО",56,410,270);tag(@"КОНЕЦ",516,410,270);
 for(int i=0;i<2;i++){int x=55+460*i;pill(@"−",x,441,61,48,0);tx(i?@"3:18":@"1:00",x+68,440,274,49,30,INK,2,MID);pill(@"+",x+356,441,61,48,0);}
 tag(@"СКОРОСТЬ",55,511,400);segments(@[@"Медленно",@"Обычно",@"Быстро"],55,548,421,0);pill(@"Повторять по кругу   ✓",516,547,430,45,1);pill(@"Начать практику",516,603,430,45,2);foot(0);
}
static void stage(int result){
 [[UIImage imageNamed:@"field.jpg"] drawInRect:R(0,0,1024,768)];
 if(!result){
 tx(@"Ноктюрн № 2",26,22,330,42,28,WHITE,2,LEFT);tx(@"Ф. Шопен    /    Нормал",26,63,330,28,16,GOLD,0,LEFT);
 tx(@"★  ★  ★  ☆  ☆",323,15,378,45,26,GOLD,0,MID);meter(351,70,322,62);
 tx(@"048 720",707,20,205,52,34,WHITE,4,RIGHT);pill(@"Ⅱ",933,22,61,52,4);
 int ys[]={248,293,347,400,461,523,589,660};int lanes[]={2,6,3,8,4,2,6,4};
 for(int i=0;i<8;i++){CGFloat u=(ys[i]-220)/452.;CGFloat w=20+70*u,x=512+(lanes[i]-5)*w;
 if(i==7){grad(R(x-w*.28,498,w*.56,163),0xd87e32,0xffe7ab,8);}
 [[UIImage imageNamed:i==7?@"note_orange.png":@"note_white.png"] drawInRect:R(x-w/2,ys[i]-w*.15,w,w*.30)];}
 tx(@"Идеально",337,405,350,48,33,WHITE,3,MID);tx(@"64",346,446,332,65,48,GOLD,4,MID);
 for(int i=0;i<11;i++)grad(R(4+92.5*i,687,90.5,80),i==4?0xffc574:0xfffbec,i==4?0xcd631f:0xc7bca8,4);
 }else{
 CGContextRef c=UIGraphicsGetCurrentContext();CGContextSetAlpha(c,.55);box(R(0,0,1024,768),0x081c1a,0);CGContextSetAlpha(c,1);
 card(185,75,654,614);rim(R(194,84,636,596),0xb59a67,7);tx(@"ФРЕДЕРИК ШОПЕН",216,111,592,30,14,RED,1,MID);
 tx(@"Ноктюрн № 2",216,153,592,61,44,INK,2,MID);tx(@"★   ★   ★   ★   ☆",225,227,574,50,31,0xb1782b,0,MID);
 tx(@"048 720",210,282,604,73,54,TEAL,4,MID);tx(@"Новый рекорд    ·    точность 96,4 %",207,351,610,35,18,RED,1,MID);
 row(@"Идеально    /    Отлично",@"267    /    24",242,407,540);row(@"Удержания    /    Промахи",@"38    /    4",242,461,540);row(@"Лучшее комбо",@"64",242,515,540);
 pill(@"В библиотеку",241,598,252,53,0);pill(@"Ещё раз",516,598,264,53,2);
 }}
static void modes(void){
 head(@"Режимы",@"Выберите занятие");
 NSArray *title=@[@"Кампании",@"Марафон",@"Практика",@"Концерт-попурри",@"Угадай произведение",@"Запись с пианино",@"Лента эпох",@"Лавка"];
 NSArray *sub=@[@"50 этапов в каждой кампании",@"Серия пьес до 30 промахов",@"Повтор любого фрагмента",@"Пять пьес без перерыва",@"Десять вопросов на слух",@"Создание карты с MIDI-клавиатуры",@"История музыки в портретах",@"Темы, инструменты и оформление"];
 for(int i=0;i<8;i++){
 int x=25+(i%2)*498,y=101+(i/2)*144;card(x,y,475,125);
 portrait((@[@"bach",@"beethoven",@"chopin",@"mozart",@"vivaldi",@"liszt",@"debussy",@"tchaikovsky"])[i],x+23,y+26,72);
 tx(title[i],x+120,y+20,314,45,26,INK,2,LEFT);tx(sub[i],x+121,y+67,310,32,15,SUB,0,LEFT);tx(@"›",x+433,y+30,30,55,29,RED,1,MID);
 }foot(4);
}
static void studio(BOOL midi){
 head(midi?@"Запись с пианино":@"Редактор",@"Студия    /    Моя пьеса");
 card(25,100,974,567);
 segments(@[@"Ноты",@"Удержания",@"Ластик"],48,127,411,midi?0:1);
 pill(@"↶   Отменить",481,127,158,44,0);pill(@"Прослушать",653,127,151,44,0);pill(@"Сохранить",817,127,158,44,1);
 grad(R(48,195,927,304),0x153633,0x0b2628,8);
 for(int i=0;i<11;i++){int y=237+i*22;
 box(R(119,y,838,1),0x31514b,0);tx([NSString stringWithFormat:@"%d",11-i],55,y-1,44,22,12,GOLD,1,MID);}
 for(int i=0;i<32;i++){int x=119+i*26;box(R(x,233,1,247),i%4?0x244441:0x628178,0);if(!(i%4))tx(num(1+i/4),x+3,201,89,31,14,WHITE,1,LEFT);
 int y=242+22*((i*5+i/4)%10);if(i%5!=0)grad(R(x+2,y,i%7?21:70,13),i%7?WHITE:GOLD,i%7?0xd6c3a3:0xe57631,5);}
 box(R(480,221,2,260),0xfa9c6e,0);
 tx(midi?@"MIDI    ·    Вход 1":@"Такт 4    ·    00:07",50,508,322,52,20,INK,1,LEFT);tx(@"96 BPM    /    4⁄4    /    1⁄8",394,508,298,52,17,SUB,1,MID);
 pill(midi?@"●   Запись":@"▶   Проверить",743,515,231,45,2);
 for(int i=0;i<22;i++){int x=49+i*42;grad(R(x,578,41,66),i==8?GOLD:WHITE,0xd2c8af,3);rim(R(x,578,41,66),0x9b8d7a,3);}
 for(int i=0;i<21;i++)if(i%7!=2&&i%7!=6)grad(R(78+i*42,577,25,40),0x414441,0x101713,3);
 foot(3);
}
static void settings(int mode){
 NSArray *titles=@[@"Настройки",@"Профиль",@"Моя студия",@"Лавка",@"Сохранения",@"Медиатека",@"Поиск и избранное",@"Импорт и записи",@"Управление"];
 NSArray *left=@[@"Звук и оформление",@"Студент консерватории",@"Мои произведения",@"Оформление",@"Облачное сохранение",@"Мой плейлист",@"Избранное",@"Добавить музыку",@"Клавиши и звук"];
 NSArray *right=@[@"Во время игры",@"Мои достижения",@"Инструменты",@"Инструменты",@"Копии на iPad",@"Воспроизведение",@"Фильтры",@"Записи и наборы",@"Подключения"];
 NSArray *list=@[
 @[@"Инструмент|Рояль",@"Акустика|Зал",@"Задержка звука|+20 мс",@"Тема|Литография",@"Фон|По сезону",@"Звук ошибки|Щелчок"],
 @[@"Заработано звёзд|248",@"Свободно|96",@"Исполнено пьес|54",@"Любимый автор|Шопен",@"Лучшее комбо|164",@"Время за роялем|8 ч 42 мин"],
 @[@"Прелюдия № 1|02:15",@"Вечерний вальс|03:21",@"Мой этюд|01:45",@"Новая пьеса|Черновик"],
 @[@"Литография|Выбрано",@"Полночь|40 ★",@"Бархат|60 ★",@"Малахит|80 ★",@"Цвета авторов|Куплено"],
 @[@"Учётная запись|Войти",@"Прогресс|На iPad",@"Последняя копия|Сегодня, 12:30",@"Лучшие результаты|54 пьесы"],
 @[@"Менуэт|Бах",@"Ноктюрн № 2|Шопен",@"Турецкий марш|Моцарт",@"Времена года|Вивальди",@"Лунный свет|Дебюсси"],
 @[@"Ноктюрн № 2|Шопен",@"Серенада|Шуберт",@"Лунная соната|Бетховен",@"Менуэт|Бах",@"Венгерский танец|Брамс"],
 @[@"Ноты|MIDI, MusicXML",@"Архив нот|MXL",@"Текстовая запись|ABC",@"Живые записи|MP3, OGG",@"Музыкальный пакет|ZIP"],
 @[@"Режим|Залипание",@"Задержка|+20 мс",@"Метроном|Вкл.",@"Тряска поля|Выкл.",@"Подсветка|Вкл."]];
 NSArray *opts=@[
 @[@"Метроном|Выкл.",@"Тряска поля|Вкл.",@"Цвета композиторов|Вкл.",@"Лёгкая графика|Вкл.",@"Управление|Открыть ›",@"Сохранения|Открыть ›"],
 @[@"Первый концерт|Открыто",@"Без промахов|Открыто",@"Марафон|12 пьес",@"Знаток музыки|8 из 10",@"Следующий ранг|Солист"],
 @[@"Редактор карт|Открыть ›",@"Запись MIDI|Открыть ›",@"Импорт нот|Открыть ›",@"Записи|Медиатека ›"],
 @[@"Концертный рояль|Выбран",@"Клавесин|45 ★",@"Орган|75 ★",@"Электропиано|60 ★"],
 @[@"Экспорт прогресса|В файл ›",@"Восстановление|Из файла ›",@"Проверить файлы|Запустить ›",@"Сброс результатов|Подтвердить ›"],
 @[@"Источник|На iPad",@"Сортировка|По автору",@"По кругу|Вкл.",@"Перемешать|Выкл.",@"Воспроизведение|По порядку"],
 @[@"Найти|Название…",@"Композитор|Все",@"Эпоха|Все",@"Показать|С сердцем",@"Сортировка|По названию"],
 @[@"Записи на iPad|178",@"Источник|Hub по Wi-Fi",@"Установка пакета|Выбрать ZIP ›",@"Проверить файлы|Проверить ›",@"Дубликаты|Пропускать"],
 @[@"Сенсорный экран|Активен",@"Клавиатура|Привязки ›",@"MIDI|Вход 1",@"Геймпад|Не подключён"]];
 head(titles[mode],mode==3?@"Баланс    /    96 ★":@"Allegro    /    iPad");
 int tab[]={6,5,3,4,6,2,0,3,6};
 NSArray *actions=@[@[@"Калибровка",@"Готово"],@[@"Сохранения",@"Лавка"],@[@"Новая пьеса",@"Открыть редактор"],@[@"Примерить",@"Выбрать"],@[@"Синхронизировать",@"Создать копию"],@[@"Добавить запись",@"▶   Слушать"],@[@"Открыть пьесу",@"Применить"],@[@"Выбрать файл",@"Подключиться к Hub"],@[@"Калибровка",@"Готово"]];
 for(int k=0;k<2;k++){
 int x=25+k*499;card(x,102,475,562);tag(k?@"ПАРАМЕТРЫ":@"ALLEGRO    /    PERSONAL",x+25,131,420);
 heading(k?right[mode]:left[mode],x+24,163,423);line(x+24,225,425);
 NSArray *items=k?opts[mode]:list[mode];
 for(int i=0;i<items.count;i++){NSArray *a=[items[i] componentsSeparatedByString:@"|"];row(a[0],a[1],x+25,231+54*i,425);}
 pill(actions[mode][k],x+24,585,426,52,k?1:0);
 }foot(tab[mode]);
}
static void timeline(void){
 head(@"Лента эпох",@"От барокко до XX века");
 segments(@[@"Все",@"Барокко",@"Классицизм",@"Романтизм",@"XX век"],34,108,958,0);
 NSArray *n=@[@"Вивальди",@"Бах",@"Моцарт",@"Бетховен",@"Шопен",@"Лист",@"Чайковский",@"Дебюсси"];
 NSArray *pics=@[@"vivaldi",@"bach",@"mozart",@"beethoven",@"chopin",@"liszt",@"tchaikovsky",@"debussy"];
 NSArray *dates=@[@"1678 — 1741",@"1685 — 1750",@"1756 — 1791",@"1770 — 1827",@"1810 — 1849",@"1811 — 1886",@"1840 — 1893",@"1862 — 1918"];
 for(int i=0;i<8;i++){int x=34+(i%4)*242,y=184+(i/4)*249;card(x,y,228,225);
 portrait(pics[i],x+59,y+22,110);tx(n[i],x+8,y+144,212,39,26,INK,2,MID);tx(dates[i],x+10,y+180,208,30,16,RED,1,MID);}foot(4);
}
static void challenge(int mode){
 head((@[@"Угадай произведение",@"Марафон",@"Концерт-попурри"])[mode],(@[@"Вопрос 4 из 10",@"Личный рекорд    /    12 пьес",@"Программа    /    5 пьес"])[mode]);
 card(31,103,962,558);grad(R(53,124,918,216),0x2a5652,0x0a2928,9);
 tx((@[@"Какая пьеса звучит?",@"Сколько пьес вы сыграете?",@"Вечер фортепианной музыки"])[mode],81,145,862,56,35,WHITE,2,MID);
 waves(170,205,684,69,117);
 tx((@[@"Повторить отрывок    ▶",@"После 30 промахов выступление завершится",@"Открывается после 50-го этапа кампании"])[mode],84,281,856,42,18,GOLD,1,MID);
 if(!mode){
 NSArray *pieces=@[@"Менуэт",@"Лунная соната",@"Турецкий марш",@"Ноктюрн № 2"];
 for(int i=0;i<4;i++){int x=55+i%2*464,y=366+i/2*107;portrait((@[@"bach",@"beethoven",@"mozart",@"chopin"])[i],x+12,y+12,60);pill(pieces[i],x+93,y+12,344,60,0);}
 meter(66,604,652,40);tx(@"Верных ответов    3",725,586,228,43,17,INK,1,RIGHT);
 }else if(mode==1){tag(@"СЛОЖНОСТЬ",71,389,408);tag(@"СКОРОСТЬ",533,389,425);segments(@[@"Лайт",@"Нормал",@"Техника"],71,429,416,1);segments(@[@"Медленно",@"Обычно",@"Быстро"],533,429,418,1);pill(@"Начать марафон",283,542,458,61,2);}
 else{for(int i=0;i<5;i++){int x=73+179*i;portrait((@[@"bach",@"beethoven",@"chopin",@"mozart",@"debussy"])[i],x+24,375,100);
 tx((@[@"Менуэт",@"Соната № 14",@"Ноктюрн",@"Турецкий марш",@"Лунный свет"])[i],x-2,491,155,40,17,INK,1,MID);}pill(@"Перейти к кампании",278,562,468,56,1);}
 foot(4);
}
static void downloads(void){
 head(@"Музыка с компьютера",@"Hub    /    Подключено");
 card(24,100,976,568);tag(@"ПЕРЕДАЧА ПО WI-FI",56,127,600);heading(@"Библиотека на iPad",55,156,600);
 pill(@"Отключить",791,136,173,48,0);
 song(53,230,915,@"Бах    ·    Клавирные произведения",@"32 записи     /     ZIP     /     320 МБ",@"Готово",NO);
 song(53,310,915,@"Шопен    ·    Ноктюрны",@"21 запись     /     ZIP     /     400 МБ",@"60 %",YES);
 song(53,390,915,@"Дебюсси    ·    Прелюдии",@"24 записи     /     ZIP     /     180 МБ",@"Далее",NO);
 tx(@"Получено 560 из 900 МБ",55,490,590,35,19,INK,1,LEFT);meter(55,541,905,62);
 tx(@"Проверка и распаковка выполняются на iPad.",55,585,593,48,16,SUB,0,LEFT);
 pill(@"Открыть медиатеку",686,581,276,51,1);foot(2);
}
static void pausePage(void){
 stage(0);CGContextRef c=UIGraphicsGetCurrentContext();CGContextSetAlpha(c,.58);box(R(0,0,1024,768),0x0a2324,0);CGContextSetAlpha(c,1);
 card(278,143,468,482);rim(R(287,152,450,464),0xc1a06b,8);
 tx(@"Пауза",304,180,416,70,46,INK,2,MID);tx(@"Шопен    ·    Ноктюрн № 2",303,251,418,45,21,SUB,3,MID);
 pill(@"Продолжить",325,323,374,57,1);pill(@"Заново",325,401,374,57,0);pill(@"В библиотеку",325,478,374,57,0);
 tx(@"Нормал    /    Обычная скорость",303,554,418,36,15,SUB,1,MID);
}

static NSArray *names(void){return @[@"01-Library",@"02-Lounge",@"03-Hub",@"04-Campaign",@"05-Practice",@"06-Stage",@"07-Result",@"08-Modes",@"09-Editor",@"10-Midi",@"11-Settings",@"12-Profile",@"13-Studio",@"14-Shop",@"15-Saves",@"16-Player",@"17-Search",@"18-Import",@"19-Controls",@"20-Timeline",@"21-Quiz",@"22-Marathon",@"23-Concert",@"24-Transfer",@"25-Pause"];}
@interface Page:UIView
@property(nonatomic) NSInteger page;
@end
@implementation Page
-(void)drawRect:(CGRect)rect{
 switch(self.page){case 0:library();break;case 1:lounge();break;case 2:wifi();break;case 3:campaign();break;
case 4:practice();break;
case 5:stage(0);break;
case 6:stage(1);break;
case 7:modes();break;
case 8:studio(NO);break;
case 9:studio(YES);break;
case 10:settings(0);break;
case 11:settings(1);break;
case 12:settings(2);break;
case 13:settings(3);break;
case 14:settings(4);break;
case 15:settings(5);break;
case 16:settings(6);break;
case 17:settings(7);break;
case 18:settings(8);break;
case 19:timeline();break;
case 20:challenge(0);break;
case 21:challenge(1);break;
case 22:challenge(2);break;
case 23:downloads();break;
case 24:pausePage();break;}
}
-(void)touchesEnded:(NSSet *)touches withEvent:(UIEvent *)event{
 CGPoint p=[[touches anyObject] locationInView:self];int n=(int)names().count;
 int tab[]={0,3,1,12,7,11,10};
 int next=(int)(self.page+(p.x<230?n-1:1))%n;
 if(p.y>694 && self.page!=5 && self.page!=6 && self.page!=24) next=tab[MIN(6,(int)(p.x/146))];
 else if(self.page==0 && p.x>577 && p.y>530)next=p.y>589?5:p.x>780?4:1;
 else if(self.page==0 && p.x<560 && p.y<170)next=16;
 else if(self.page==1 && p.y>545 && p.x<430)next=2;
 else if(self.page==2 && p.y>330)next=23;
 else if(self.page==5 && p.y<110)next=24;
 else if(self.page==24)next=p.y>463?0:5;
 else if(self.page==7 && p.y>98 && p.y<669){int links[]={3,21,4,22,20,9,19,13};next=links[2*MIN(3,(int)((p.y-98)/144))+(p.x>512)];}
 self.page=next;[self setNeedsDisplay];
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
