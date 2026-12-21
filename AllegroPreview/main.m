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
static NSArray *names(void){return @[@"01-Library",@"02-Lounge",@"03-Hub",@"04-Campaign",@"05-Practice",@"06-Stage",@"07-Result",@"08-Modes",@"09-Editor",@"10-Midi",@"11-Settings",@"12-Profile",@"13-Studio",@"14-Shop",@"15-Saves",@"16-Player",@"17-Search",@"18-Import",@"19-Controls",@"20-Timeline",@"21-Quiz",@"22-Marathon",@"23-Concert",@"24-Transfer",@"25-Pause"];}
static BOOL upper;
static void stage(int result){
 [[UIImage imageNamed:@"field.jpg"] drawInRect:R(0,0,1024,768)];
 if(!result){
 tx(@"Ноктюрн № 2",upper?99:26,22,330,42,28,WHITE,2,LEFT);tx(@"Ф. Шопен    /    Нормал",upper?99:26,63,330,28,16,GOLD,0,LEFT);
 tx(@"★  ★  ★  ☆  ☆",323,15,378,45,26,GOLD,0,MID);meter(351,70,322,62);
 tx(@"048 720",707,20,205,52,34,WHITE,4,RIGHT);
 int ys[]={248,293,347,400,461,523,589,660};int lanes[]={2,6,3,8,4,2,6,4};
 for(int i=0;i<8;i++){CGFloat u=(ys[i]-220)/452.;CGFloat w=20+70*u,x=512+(lanes[i]-5)*w;
 if(i==7){grad(R(x-w*.28,498,w*.56,163),0xd87e32,0xffe7ab,8);}
 [[UIImage imageNamed:i==7?@"note_orange.png":@"note_white.png"] drawInRect:R(x-w/2,ys[i]-w*.15,w,w*.30)];}
 tx(@"Идеально",337,405,350,48,33,WHITE,3,MID);tx(@"64",346,446,332,65,48,GOLD,4,MID);
 for(int i=0;i<11;i++)grad(R(4+92.5*i,687,90.5,80),i==4?0xffc574:0xfffbec,i==4?0xcd631f:0xc7bca8,4);
 }}
#define C color
#define BLUE 0x254569
#define DARK 0x242e3e
#define GREY 0x64728a

static UIImage *skin(int w,int h,int style){
 UIGraphicsBeginImageContextWithOptions(CGSizeMake(w,h),NO,1);
 if(style==4){
 grad(R(0,0,w,h),0xa6bbcf,0x496685,0);box(R(0,0,w,1),0xcddbfa,0);box(R(0,h-1,w,1),0x233e61,0);
 }else if(style==5||style==6){
 box(R(0,0,w,h),style==5?0xc7ced7:0x525f6c,0);
 CGContextRef c=UIGraphicsGetCurrentContext();
 for(int i=0;i<w;i++){CGContextSetAlpha(c,i%4==0?.08:.035);box(R(i,0,1,h),i%3?0xffffff:0x0,0);}
 for(int i=0;i<h;i++){CGContextSetAlpha(c,i%3==1?.062:.02);box(R(0,i,w,1),i%2?0x0:0xffffff,0);}
 CGContextSetAlpha(c,1);
 }else{
 int top[]={0xfefefe,0x85baff,0x9cb4cc,0x596c82},low[]={0xb6c1d0,0x0361da,0x375577,0x27394c};
 grad(R(1,1,w-2,h-2),top[style],low[style],8);
 CGContextRef ctx=UIGraphicsGetCurrentContext();CGContextSaveGState(ctx);
 [[UIBezierPath bezierPathWithRoundedRect:R(2,2,w-4,h-4) cornerRadius:7] addClip];CGContextSetAlpha(ctx,.24);box(R(1,1,w-2,h/2-1),0xffffff,0);CGContextRestoreGState(ctx);
 rim(R(1,1,w-2,h-2),style?0x2b456a:0x80899a,8);
 }
 UIImage *im=UIGraphicsGetImageFromCurrentImageContext();UIGraphicsEndImageContext();return im;
}
static UIView *surface(UIView *p,CGRect r,int c,int rad){
 UIView *v=[[UIView alloc]initWithFrame:r];v.backgroundColor=C(c);v.layer.cornerRadius=rad;
 if(rad){v.layer.borderWidth=1;v.layer.borderColor=C(0x8594a6).CGColor;v.clipsToBounds=YES;}[p addSubview:v];return v;
}
static UILabel *lab(UIView *p,NSString *s,int x,int y,int w,int h,int sz,int co,int bold,int align){
 UILabel*l=[[UILabel alloc]initWithFrame:R(x,y,w,h)];l.backgroundColor=UIColor.clearColor;l.text=s;l.textAlignment=align;l.textColor=C(co);
 l.font=bold?[UIFont boldSystemFontOfSize:sz]:[UIFont systemFontOfSize:sz];l.adjustsFontSizeToFitWidth=YES;l.minimumScaleFactor=.69;[p addSubview:l];return l;
}
static UIButton *btn(UIView*p,NSString*t,int x,int y,int w,int h,int type){
 UIButton*b=[UIButton buttonWithType:UIButtonTypeCustom];b.frame=R(x,y,w,h);
 [b setBackgroundImage:skin(w,h,type) forState:UIControlStateNormal];[b setTitle:t forState:UIControlStateNormal];
 [b setTitleColor:C(type?0xffffff:0x26354a) forState:UIControlStateNormal];b.titleLabel.font=[UIFont boldSystemFontOfSize:h<42?15:17];b.titleLabel.adjustsFontSizeToFitWidth=YES;
 [b setTitleShadowColor:type?[UIColor colorWithWhite:0 alpha:.45]:UIColor.whiteColor forState:UIControlStateNormal];b.titleLabel.shadowOffset=CGSizeMake(0,type?-1:1);[p addSubview:b];return b;
}
static void seg(UIView*p,NSArray*a,int x,int y,int w,int k){
 UISegmentedControl *s=[[UISegmentedControl alloc]initWithItems:a];s.frame=R(x,y,w,42);s.selectedSegmentIndex=k;
 [s setBackgroundImage:[skin(48,42,0) stretchableImageWithLeftCapWidth:18 topCapHeight:18] forState:UIControlStateNormal barMetrics:UIBarMetricsDefault];
 [s setBackgroundImage:[skin(48,42,2) stretchableImageWithLeftCapWidth:18 topCapHeight:18] forState:UIControlStateSelected barMetrics:UIBarMetricsDefault];
 [s setTitleTextAttributes:@{NSFontAttributeName:[UIFont boldSystemFontOfSize:15],NSForegroundColorAttributeName:C(DARK)} forState:UIControlStateNormal];
 [s setTitleTextAttributes:@{NSFontAttributeName:[UIFont boldSystemFontOfSize:15],NSForegroundColorAttributeName:UIColor.whiteColor} forState:UIControlStateSelected];
 [p addSubview:s];
}
static void photo(UIView*p,NSString*n,int x,int y,int size){
 UIImageView*v=[[UIImageView alloc]initWithImage:[UIImage imageNamed:[n stringByAppendingString:@".png"]]];v.contentMode=UIViewContentModeScaleAspectFill;v.frame=R(x,y,size,size);v.layer.cornerRadius=7;v.layer.borderWidth=1;v.layer.borderColor=C(0x617186).CGColor;v.clipsToBounds=YES;[p addSubview:v];
}
static NSArray *pics(void){return @[@"bach",@"beethoven",@"chopin",@"mozart",@"vivaldi",@"debussy",@"liszt",@"tchaikovsky"];}
static NSArray *comps(void){return @[@"И. С. Бах",@"Л. ван Бетховен",@"Ф. Шопен",@"В. А. Моцарт",@"А. Вивальди",@"К. Дебюсси",@"Ф. Лист",@"П. И. Чайковский"];}
static NSArray *tracks(void){return @[@"Minuet, BWV Anh. 114",@"Jesu, Joy of Man’s Desiring",@"Toccata and Fugue, BWV 565",@"Клавирный концерт ре минор BWV 1052",@"Invention in A minor, BWV 784",@"Brandenburg Concerto No. 3, Mov. I",@"Concerto for Violin and Oboe, BWV 1060"];}
static void bar(UIView*p,NSString*t,int x,int w){
 UIImageView *v=[[UIImageView alloc]initWithImage:skin(w,55,4)];v.frame=R(x,0,w,55);[p addSubview:v];
 UILabel*l=lab(p,t,x+5,0,w-10,54,22,0xffffff,1,MID);l.shadowColor=C(0x344860);l.shadowOffset=CGSizeMake(0,-1);
}
static void rule(UIView*p,int x,int y,int w){surface(p,R(x,y,w,1),0xbac2cb,0);}
static void stripe(UIView*p,NSString*t,int x,int y,int w){
 surface(p,R(x,y,w,32),0xd9dfe8,0);lab(p,t,x+14,y,w-27,32,14,0x475c77,1,LEFT);rule(p,x,y+31,w);
}
static void playdot(UIView*p,int x,int y){
 UIButton *b=btn(p,@"▶",x,y,38,38,1);b.layer.cornerRadius=19;b.layer.borderWidth=2;b.layer.borderColor=UIColor.whiteColor.CGColor;b.clipsToBounds=YES;
}
static void actions(UIView*p,NSArray*labels,int y){
 int n=(int)labels.count;int w=(656-(n-1)*10)/n;
 for(int i=0;i<n;i++)btn(p,labels[i],344+i*(w+10),y,w,51,i==n-1?1:0);
}
static void options(UIView*p,int y){
 lab(p,@"Сложность",344,y,308,28,15,BLUE,1,LEFT);lab(p,@"Скорость",678,y,320,28,15,BLUE,1,LEFT);
 seg(p,@[@"Лайт",@"Нормал",@"Техника"],344,y+30,316,1);seg(p,@[@"Медленно",@"Обычно",@"Быстро"],678,y+30,322,1);
}
static void body(UIView*p,int m,int y,int a){
 if(m==0||m==1||m==16){
 if(m==0)options(p,a);
 if(m==1){lab(p,@"Оформление игрового поля",344,a,640,28,15,BLUE,1,LEFT);seg(p,@[@"Орех",@"Ноктюрн",@"Мрамор",@"Малахит",@"Бордо"],344,a+30,656,0);}
 if(m==16){seg(p,@[@"Все пьесы",@"Избранное",@"Недавние"],344,a+17,656,0);}
 actions(p,m==0?@[@"Практика",@"В избранное",@"Играть"]:m==1?@[@"Повтор",@"Wi-Fi и Hub",@"Пауза"]:@[@"Слушать",@"Открыть пьесу"],a+88);
 UIView*b=surface(p,R(342,y,660,462),0xffffff,11);
 stripe(b,m==0?@"Иоганн Себастьян Бах    •    12 пьес":m==1?@"Сейчас играет    •    0:26 из 1:16":@"Поиск по названию или композитору",1,1,658);
 for(int i=0;i<7;i++){
 int r=33+i*61;
 if(!i)surface(b,R(1,r,658,60),0xe4effe,0);
 playdot(b,14,r+11);
 lab(b,tracks()[i],66,r+4,465,28,17,i?DARK:0x114994,1,LEFT);
 lab(b,(@[@"1:16    •    Лучший результат 48 720",@"1:57    •    Не играли",@"2:18    •    Лучший результат 32 180",@"2:29    •    Не играли",@"1:21    •    Не играли",@"1:59    •    Не играли",@"2:13    •    Не играли"])[i],66,r+30,468,23,14,GREY,0,LEFT);
 lab(b,i==0?@"★★★":i==2?@"★★☆":@"☆☆☆",534,r,90,60,17,(i==0||i==2)?0xb07808:0x99a3af,0,RIGHT);
 lab(b,i?@"›":@"✓",626,r,28,60,21,i?GREY:BLUE,1,MID);if(i<6)rule(b,1,r+60,658);
 }return;}
 if(m==2||m==23){
 UIView*b=surface(p,R(342,y,660,462),0xffffff,11);stripe(b,m==2?@"Первое подключение":@"Передача по Wi-Fi",1,1,658);
 if(m==2){
 lab(b,@"Подключение к Hub",27,53,603,44,25,DARK,1,LEFT);
 NSArray*steps=@[@"В одной сети Wi-Fi откройте Hub на компьютере.",@"В разделе «Телефон» нажмите «Найти устройства».",@"Сверьте отпечаток и введите код с компьютера."];
 for(int i=0;i<3;i++){lab(b,[@(i+1) stringValue],25,111+i*45,32,38,18,BLUE,1,MID);lab(b,steps[i],68,111+i*45,563,38,17,DARK,0,LEFT);}
 rule(b,25,264,608);lab(b,@"Отпечаток    A6D2   14BF   920C",27,272,600,53,17,BLUE,1,MID);
 for(int i=0;i<6;i++){int x=100+75*i+(i>2?18:0);surface(b,R(x,343,65,70),0xf0f4fa,8);lab(b,[@"482716" substringWithRange:NSMakeRange(i,1)],x,343,65,70,34,BLUE,1,MID);}
 }else{
 for(int i=0;i<3;i++){int r=57+88*i;photo(b,pics()[i],20,r,62);
 lab(b,(@[@"Бах • Клавирные произведения",@"Бетховен • Сонаты",@"Шопен • Ноктюрны"])[i],101,r,424,30,18,DARK,1,LEFT);
 lab(b,(@[@"320 МБ",@"400 МБ",@"180 МБ"])[i],101,r+33,280,25,15,GREY,0,LEFT);
 lab(b,(@[@"Готово",@"60 %",@"В очереди"])[i],506,r,130,62,16,BLUE,1,RIGHT);rule(b,19,r+75,619);}
 lab(b,@"Получено 560 из 900 МБ",25,343,602,42,19,DARK,1,LEFT);
 UIProgressView*progress=[[UIProgressView alloc]initWithProgressViewStyle:UIProgressViewStyleDefault];progress.frame=R(25,408,605,9);progress.progress=.622;[b addSubview:progress];}
 lab(p,m==2?@"Введите код из Hub":@"После передачи записи появятся в медиатеке.",344,a,656,70,18,BLUE,1,MID);
 actions(p,m==2?@[@"Отмена",@"Подключить"]:@[@"Отключить",@"Медиатека"],a+88);return;}
 if(m==8||m==9||m==4){
 UIView*b=surface(p,R(342,y,660,462),0xffffff,10);stripe(b,m==4?@"Ноктюрн № 2     •     Шопен":@"Моя пьеса    •    96 BPM    •    4/4",1,1,658);
 UIView*g=surface(b,R(18,57,624,257),0x243344,6);
 for(int i=0;i<11;i++){lab(g,[@(11-i) stringValue],5,10+21*i,30,21,12,0xb7cde7,1,MID);surface(g,R(38,31+i*21,570,1),0x465c78,0);}
 for(int i=0;i<24;i++){int x=39+i*23;surface(g,R(x,10,1,232),i%4?0x354659:0x728eac,0);if(i%5!=0)surface(g,R(x+1,15+21*((i*4+i/3)%10),i%7?19:61,10),i%7?0xfffefa:0xf69931,4);}
 surface(g,R(237,7,2,241),0xffca48,0);
 if(m==4){
 lab(b,@"Начало   1:00",22,324,300,40,18,DARK,1,LEFT);lab(b,@"Конец   3:18",337,324,294,40,18,DARK,1,LEFT);
 for(int i=0;i<2;i++){UISlider*sl=[[UISlider alloc]initWithFrame:R(25+315*i,375,286,50)];sl.value=i?.76:.23;[b addSubview:sl];}
 }else for(int i=0;i<18;i++){int x=24+i*34;surface(b,R(x,343,34,92),0xfffefd,3);if(i&&i%7!=3&&i%7!=5)surface(b,R(x-11,343,22,59),0x242933,2);}
 if(m==4)options(p,a);else seg(p,@[@"Ноты",@"Удержания",@"Ластик"],344,a+20,656,1);
 actions(p,m==4?@[@"Повторять",@"Прослушать",@"Начать"]:m==8?@[@"Отмена",@"Прослушать",@"Сохранить"]:@[@"Отмена",@"MIDI-вход",@"Запись"],a+88);return;}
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
 NSArray *actionsList=@[@[@"Калибровка",@"Готово"],@[@"Сохранения",@"Лавка"],@[@"Новая пьеса",@"Открыть редактор"],@[@"Примерить",@"Выбрать"],@[@"Синхронизировать",@"Создать копию"],@[@"Добавить запись",@"▶   Слушать"],@[@"Открыть пьесу",@"Применить"],@[@"Выбрать файл",@"Подключиться к Hub"],@[@"Калибровка",@"Готово"]];
 NSArray *data=nil,*buttons=nil;NSString *section=nil,*desc=nil;
 if(m>=10&&m<=18){int i=m-10;data=[list[i] arrayByAddingObjectsFromArray:opts[i]];section=left[i];desc=right[i];buttons=actionsList[i];}
 else if(m==19||m==7){
 NSArray *modes=@[@"Кампании",@"Марафон",@"Практика фрагмента",@"Концерт-попурри",@"Угадай произведение",@"Запись с пианино",@"Лента эпох",@"Лавка"];
 NSArray *dates=@[@"1685 – 1750",@"1770 – 1827",@"1810 – 1849",@"1756 – 1791",@"1678 – 1741",@"1862 – 1918",@"1811 – 1886",@"1840 – 1893"];
 int order[]={4,0,3,1,2,6,7,5};
 for(int i=0;i<8;i++){int j=order[i],x=343+(i%2)*335,r=y+117*(i/2);
 UIView*b=surface(p,R(x,r,323,108),0xffffff,9);photo(b,pics()[j],13,18,72);
 lab(b,m==7?modes[i]:comps()[j],98,19,208,36,18,DARK,1,LEFT);lab(b,m==7?@"Открыть  ›":dates[j],98,56,192,31,15,BLUE,0,LEFT);}
 seg(p,m==7?@[@"Все режимы",@"Недавние"]:@[@"Все эпохи",@"Барокко",@"Классицизм",@"Романтизм"],344,a+16,656,0);
 actions(p,@[@"Назад",@"Открыть"],a+88);return;}
 else if(m==3){
 UIView*b=surface(p,R(342,y,660,462),0xffffff,11);stripe(b,@"Барокко    /    12 из 50 этапов пройдено",1,1,658);
 for(int i=0;i<25;i++){int x=15+i%5*127,r=49+i/5*64;btn(b,[NSString stringWithFormat:@"%02d   %@",i+1,i<12?@"★★★":i==12?@"▶":@"–"],x,r,119,54,i==12?1:i<12?2:0);}
 photo(b,@"vivaldi",18,384,61);lab(b,@"13. Времена года. Весна",99,384,511,32,20,DARK,1,LEFT);lab(b,@"Антонио Вивальди",99,417,490,25,16,GREY,0,LEFT);
 options(p,a);actions(p,@[@"Список кампаний",@"Начать этап"],a+88);return;}
 else{
 section=(@[@"Вопрос 4 из 10",@"Марафон до 30 промахов",@"Концерт из пяти пьес"])[m-20];
 desc=(@[@"Какая пьеса звучит?",@"Лучший результат    •    12 пьес",@"Открывается после 50-го этапа"])[m-20];
 data=@[@"Менуэт|Бах",@"Лунная соната|Бетховен",@"Турецкий марш|Моцарт",@"Ноктюрн № 2|Шопен",@"Лунный свет|Дебюсси"];
 buttons=m==20?@[@"Повторить отрывок",@"Ответить"]:m==21?@[@"Правила",@"Начать марафон"]:@[@"Назад",@"К кампаниям"];}
 UIView*b=surface(p,R(342,y,660,462),0xffffff,11);stripe(b,section,1,1,658);
 int rows=(int)data.count;int h=MIN(73,423/rows);
 for(int i=0;i<rows;i++){
 NSArray *entry=[data[i] componentsSeparatedByString:@"|"];int r=34+i*h;
 lab(b,entry[0],18,r,385,h,17,DARK,1,LEFT);
 if([entry[1] isEqual:@"Вкл."]||[entry[1] isEqual:@"Выкл."]){
 UISwitch *s=[[UISwitch alloc]initWithFrame:R(581,r+(h-31)/2,53,31)];s.on=[entry[1] isEqual:@"Вкл."];[b addSubview:s];
 }else lab(b,entry[1],409,r,230,h,16,BLUE,0,RIGHT);
 if(i<rows-1)rule(b,15,r+h,629);}
 if(m==21)options(p,a);else lab(p,desc,348,a+9,648,57,20,BLUE,1,MID);
 actions(p,buttons,a+88);
}
@interface Game:UIView
@end
@implementation Game
-(void)drawRect:(CGRect)r{stage(0);}
@end
@interface Page:UIView<UITableViewDataSource,UITableViewDelegate>
@property(nonatomic)NSInteger page;
@property(nonatomic,strong)UITableView* table;
@end
@implementation Page
-(NSInteger)tableView:(UITableView*)tv numberOfRowsInSection:(NSInteger)s{return 8;}
-(UITableViewCell*)tableView:(UITableView*)tv cellForRowAtIndexPath:(NSIndexPath*)index{
 int i=(int)index.row;UITableViewCell*c=[[UITableViewCell alloc]initWithStyle:UITableViewCellStyleDefault reuseIdentifier:nil];
 UIView*v=c.contentView;c.selectionStyle=UITableViewCellSelectionStyleNone;c.backgroundColor=C(i?0xf8f9fb:0x2675d6);
 if(!i){UIImageView *bg=[[UIImageView alloc]initWithImage:skin(317,70,1)];bg.frame=R(-5,-3,327,76);[v addSubview:bg];}
 photo(v,pics()[i],12,8,54);lab(v,comps()[i],79,8,215,29,17,i?DARK:0xffffff,1,LEFT);
 lab(v,(@[@"12 пьес",@"13 пьес",@"Фортепианная музыка",@"13 пьес",@"8 пьес",@"Фортепианная музыка",@"Этюды",@"Фортепианная музыка"])[i],79,36,210,25,14,i?GREY:0xe8f4ff,0,LEFT);
 lab(v,@"›",289,0,21,68,24,i?GREY:0xffffff,1,MID);return c;
}
-(void)show:(int)m{
 _page=m;
 for(UIView*v in self.subviews)[v removeFromSuperview];self.table=nil;
 self.backgroundColor=[UIColor colorWithPatternImage:skin(64,64,5)];
 if(m==5||m==6||m==24){
 Game *g=[[Game alloc]initWithFrame:self.bounds];[self addSubview:g];[g setNeedsDisplay];
 if(m==5){btn(self,@"Ⅱ",upper?24:937,21,63,49,2);return;}
 UIView *veil=surface(self,self.bounds,0x000000,0);veil.alpha=.48;
 UIView*modal=surface(self,R(240,144,544,480),0xd8dfe9,13);bar(modal,m==6?@"Итоги":@"Пауза",0,544);
 int offset=upper?142:71;
 lab(modal,@"Ноктюрн № 2",21,offset,502,48,28,DARK,1,MID);
 lab(modal,@"Ф. Шопен   •   Нормал   •   Обычно",21,offset+50,502,39,18,GREY,0,MID);
 UIView*st=surface(modal,R(20,offset+106,504,189),0xffffff,9);
 NSArray*stats=m==6?@[@"Счёт      48 720",@"Точность      96,4 %",@"Лучшее комбо      64"]:@[@"Счёт      38 540",@"Комбо      64",@"Время      1:24"];
 for(int i=0;i<3;i++){lab(st,stats[i],12,i*63,480,62,19,BLUE,1,MID);if(i<2)rule(st,17,i*63+62,470);}
 int y=upper?70:407;btn(modal,@"В меню",20,y,144,50,0);btn(modal,@"Заново",173,y,144,50,0);btn(modal,m==6?@"Ещё раз":@"Продолжить",326,y,198,50,1);return;
 }
 NSArray *namesRU=@[@"Аллегро",@"Гостиная",@"Wi-Fi и Hub",@"Кампании",@"Практика",@"Игра",@"Итоги",@"Режимы",@"Редактор",@"Запись MIDI",@"Настройки",@"Профиль",@"Моя студия",@"Лавка",@"Сохранения",@"Плеер",@"Избранное",@"Импорт",@"Управление",@"Лента эпох",@"Викторина",@"Марафон",@"Концерт",@"Передача",@"Пауза"];
 bar(self,@"Композиторы",0,317);bar(self,namesRU[m],318,706);btn(self,@"Настройки",899,8,114,38,2);
 btn(self,@"‹  Пьесы",330,8,90,38,2).hidden=m==0;
 surface(self,R(317,0,2,768),0x46556c,0);
 UIView*sidebar=surface(self,R(0,55,317,713),0xe6eaf0,0);
 seg(sidebar,@[@"Все",@"Избранное"],10,10,297,m==16?1:0);
 UITableView*t=[[UITableView alloc]initWithFrame:R(0,63,317,560) style:UITableViewStylePlain];self.table=t;
 t.rowHeight=70;t.estimatedRowHeight=0;t.dataSource=self;t.delegate=self;t.separatorColor=C(0xb7c1cb);t.separatorInset=UIEdgeInsetsZero;t.backgroundColor=C(0xf8f9fb);t.scrollEnabled=NO;
 [sidebar addSubview:t];[t reloadData];[t layoutIfNeeded];
 lab(sidebar,@"32 композитора   •   228 пьес",4,633,309,55,15,GREY,1,MID);
 int a=upper?69:528,y=upper?220:66;
 body(self,m,y,a);
 UIImageView*toolbar=[[UIImageView alloc]initWithImage:skin(705,78,6)];toolbar.frame=R(319,690,705,78);[self addSubview:toolbar];
 NSArray *tn=@[@"Пьесы",@"Кампании",@"Гостиная",@"Студия",@"Режимы",@"Профиль"];
 int active[]={0,2,2,1,0,0,0,4,3,3,-1,5,3,4,5,2,0,3,-1,4,4,4,4,2,0};
 for(int i=0;i<6;i++)btn(self,tn[i],329+i*115,704,109,48,active[m]==i?1:3);
}
-(void)touchesEnded:(NSSet*)touches withEvent:(UIEvent*)evt{[self show:(self.page+1)%25];}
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
 Page *v=self.view;[v show:0];CGRect b=v.superview.bounds;
 v.center=CGPointMake(CGRectGetMidX(b),CGRectGetMidY(b));CGFloat k=MIN(b.size.width/1024.,b.size.height/768.);
 if([[NSProcessInfo processInfo].arguments containsObject:@"--capture"]){
 NSString *dir=[NSHomeDirectory() stringByAppendingPathComponent:@"Documents"];
 for(int version=0;version<2;version++)for(int i=0;i<names().count;i++){@autoreleasepool{
 upper=version;[v show:i];[v setNeedsLayout];[v layoutIfNeeded];[CATransaction flush];[v setNeedsDisplay];[v.layer displayIfNeeded];UIGraphicsBeginImageContextWithOptions(v.bounds.size,YES,1);
 [v.layer renderInContext:UIGraphicsGetCurrentContext()];UIImage *im=UIGraphicsGetImageFromCurrentImageContext();UIGraphicsEndImageContext();
 NSString *dest=[dir stringByAppendingPathComponent:[NSString stringWithFormat:@"%@-%@.png",upper?@"B":@"A",names()[i]]];
 if(![UIImagePNGRepresentation(im) writeToFile:dest atomically:YES])return;
 }}
 [@"OK" writeToFile:[dir stringByAppendingPathComponent:@"ready"] atomically:YES encoding:NSUTF8StringEncoding error:NULL];upper=NO;[v show:0];
 }
 v.transform=CGAffineTransformMakeScale(k,k);
}
@end
int main(int argc,char **argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,NSStringFromClass([App class]));}}
