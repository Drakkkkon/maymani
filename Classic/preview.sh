cat > Info.plist <<'END'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleIdentifier</key><string>kz.telegraph.preview</string>
<key>CFBundleExecutable</key><string>Telegraph</string>
<key>CFBundleName</key><string>Telegraph</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleShortVersionString</key><string>0.4.1</string>
<key>CFBundleSupportedPlatforms</key><array><string>iPhoneSimulator</string></array>
<key>MinimumOSVersion</key><string>15.0</string>
<key>UIDeviceFamily</key><array><integer>2</integer></array>
<key>UIRequiresFullScreen</key><true/>
<key>UIStatusBarHidden</key><true/>
<key>UISupportedInterfaceOrientations</key><array><string>UIInterfaceOrientationLandscapeLeft</string><string>UIInterfaceOrientationLandscapeRight</string></array>
</dict></plist>

END
cat > main.m <<'END'
#import <UIKit/UIKit.h>
#define R CGRectMake
UIColor*C(int c){return [UIColor colorWithRed:(c>>16)/255. green:(c>>8&255)/255. blue:(c&255)/255. alpha:1];}
UIView*v;
UIView* box(int x,int y,int w,int h,int r,int a,int b){
 UIView*u=[[UIView alloc]initWithFrame:R(x,y,w,h)];[v addSubview:u];u.backgroundColor=C(a);u.layer.cornerRadius=r;
 if(a!=b){CAGradientLayer*g=[CAGradientLayer layer];g.frame=u.bounds;g.colors=@[(id)C(a).CGColor,(id)C(b).CGColor];g.cornerRadius=r;[u.layer addSublayer:g];}
 if(r){u.layer.borderWidth=1;u.layer.borderColor=[UIColor colorWithWhite:0 alpha:.22].CGColor;}
 return u;}
#define W 0xffffff
#define B 0x374b67
#define D 0x213046
void t(NSString*s,int x,int y,int w,int h,int f,int c,int align){
 UILabel*l=[[UILabel alloc]initWithFrame:R(x,y,w,h)];l.text=s;l.numberOfLines=0;l.textAlignment=align;l.font=[UIFont fontWithName:f<0?@"HelveticaNeue-Bold":@"HelveticaNeue" size:abs(f)];l.textColor=C(c);if(c==W){l.shadowColor=[UIColor colorWithWhite:0 alpha:.36];l.shadowOffset=CGSizeMake(0,-1);}[v addSubview:l];}
void shade(UIView*u){u.layer.shadowOpacity=.34;u.layer.shadowRadius=2;u.layer.shadowOffset=CGSizeMake(0,2);}
void glass(UIView*u){
 CAGradientLayer*g=[CAGradientLayer layer];g.frame=u.bounds;g.cornerRadius=u.layer.cornerRadius;
 g.colors=@[(id)[UIColor colorWithWhite:1 alpha:.48].CGColor,(id)[UIColor colorWithWhite:1 alpha:.12].CGColor,(id)[UIColor colorWithWhite:0 alpha:.08].CGColor,(id)[UIColor colorWithWhite:1 alpha:.08].CGColor];g.locations=@[@0,@.485,@.505,@1];[u.layer addSublayer:g];}
void glyph(NSString*n,int x,int y,int w,int h,int color){
 UIImageView*m=[[UIImageView alloc]initWithFrame:R(x,y,w,h)];m.image=[[UIImage systemImageNamed:n] imageWithRenderingMode:UIImageRenderingModeAlwaysTemplate];m.tintColor=C(color);m.contentMode=UIViewContentModeScaleAspectFit;m.layer.shadowOffset=CGSizeMake(0,-1);m.layer.shadowOpacity=.34;m.layer.shadowRadius=.4;[v addSubview:m];}
void linen(int x,int y,int w,int h,float alpha){
 UIGraphicsBeginImageContextWithOptions(CGSizeMake(128,128),NO,1);
 unsigned int seed=93;
 for(int j=0;j<128;j++)for(int i=0;i<128;i++){
 seed=seed*1664525+1013904223;
 float d=((int)(seed>>24)-128)*.002+((i%4==0)?.22:-.07)+((j%3==0)?.25:-.1);
 [[UIColor colorWithWhite:d>0?1:0 alpha:fabs(d)]setFill];UIRectFill(R(i,j,1,1));}
 UIView*u=box(x,y,w,h,0,W,W);u.backgroundColor=[UIColor colorWithPatternImage:UIGraphicsGetImageFromCurrentImageContext()];u.alpha=alpha;UIGraphicsEndImageContext();}
void photo(int i,int x,int y,int w,int h,int r){
 UIImageView*m=[[UIImageView alloc]initWithFrame:R(x,y,w,h)];m.image=[UIImage imageNamed:[NSString stringWithFormat:@"pic%d.jpg",i]];m.contentMode=UIViewContentModeScaleAspectFill;m.clipsToBounds=YES;m.layer.cornerRadius=r;m.layer.borderWidth=1;m.layer.borderColor=[UIColor colorWithWhite:0 alpha:.3].CGColor;[v addSubview:m];}
void btn(NSString*s,int x,int y,int w){UIView*b=box(x,y,w,32,6,0x7190b9,0x35547c);glass(b);shade(b);
 if([s isEqual:@"+"])glyph(y==725?@"paperclip":@"square.and.pencil",x+w/2-10,y+6,20,20,W);
 else t(s,x,y,w,32,-14,W,1);}
void icon(int i,int x,int y){
 shade(box(x,y,50,50,8,W,W));
 if(i==1||i==3||i==5||i==6){int c=(int[]){0,0x8e4520,0,0x5a417e,0,0x215486,0x73543c}[i];
 glass(box(x,y,50,50,8,c+0x484848,c));glyph(i==1?@"book.fill":i==3?@"paintbrush.fill":i==5?@"mountain.2.fill":@"doc.text.fill",x+9,y+9,32,32,W);}
 else photo(i,x,y,50,50,8);}
void balloon(int x,int y,int w,int h,int right){
 UIBezierPath*p=[UIBezierPath bezierPathWithRoundedRect:R(0,0,w,h) cornerRadius:18];
 UIBezierPath*q=[UIBezierPath bezierPath];[q moveToPoint:CGPointMake(2,h-25)];[q addQuadCurveToPoint:CGPointMake(-10,h-1) controlPoint:CGPointMake(3,h-6)];[q addQuadCurveToPoint:CGPointMake(26,h-12) controlPoint:CGPointMake(11,h+1)];[q closePath];[q applyTransform:CGAffineTransformMake(right?-1:1,0,0,1,right?w:0,0)];[p appendPath:right?q:[q bezierPathByReversingPath]];
 UIView*u=box(x,y,w,h,0,W,W);u.backgroundColor=UIColor.clearColor;
 CAGradientLayer*g=[CAGradientLayer layer];g.frame=R(-12,0,w+24,h);g.colors=@[(id)C(right?0xf4ffe4:W).CGColor,(id)C(right?0xd4fa9a:0xf8f8f8).CGColor,(id)C(right?0xb7ed6f:0xe6e7e9).CGColor,(id)C(right?0x98d355:0xd0d2d5).CGColor,(id)C(right?0xb2e478:0xf1f1f1).CGColor];g.locations=@[@0,@.14,@.38,@.92,@1];
 CAShapeLayer*mask=[CAShapeLayer layer];mask.path=p.CGPath;mask.frame=R(12,0,w,h);g.mask=mask;[u.layer addSublayer:g];u.layer.shadowPath=p.CGPath;shade(u);
 UIView*shine=box(x+8,y+1,w-16,13,6,W,W);shine.alpha=.27;}
void bubble(NSString*s,int y,int w,int h,int right,NSString*time){
 int x=right?994-w:346;balloon(x,y,w,h,right);
 t(s,x+16,y+5,w-30,h==244?35:h-23,18,0x16232c,0);t(time,x+8,y+h-23,w-22,18,12,0x495a65,2);}
void rows(NSString*head,NSArray*items,int y){
 t(head,376,y,575,32,-17,B,0);y+=36;shade(box(362,y,620,items.count*54,11,W,0xf7f8fa));
 for(NSString*s in items){NSArray*a=[s componentsSeparatedByString:@"|"];int n=(int)[items indexOfObject:s];glass(box(375,y+12,30,30,6,0x6fa9dc,0x20457b));NSDictionary*symbols=@{@"Устройства":@"desktopcomputer",@"Конфиденциальность":@"lock.fill",@"Уведомления и звуки":@"bell.fill",@"Данные и память":@"externaldrive.fill",@"Оформление":@"paintbrush.fill",@"Размер текста":@"textformat",@"Автозагрузка видео":@"video.fill",@"Лимит кеша":@"internaldrive.fill",@"Создать папку":@"folder.badge.plus",@"Изменить порядок":@"list.bullet",@"Написать сообщение":@"square.and.pencil",@"Поделиться контактом":@"square.and.arrow.up",@"Изменить контакт":@"pencil",@"Группы":@"person.3.fill",@"Каналы":@"megaphone.fill",@"Архив":@"archivebox.fill",@"Работа":@"briefcase.fill",@"Все чаты":@"bubble.left.fill",@"Личные":@"person.fill",@"Озеро • фотография":@"photo.fill",@"Обложка.pdf":@"doc.fill",@"Запись встречи.m4a":@"mic.fill"};glyph(symbols[a[0]]?:@[@"person.fill",@"bell.fill",@"photo.fill",@"folder.fill",@"textformat"][n%5],380,y+17,20,20,W);t(a[0],417,y,295,54,-17,D,0);t(a.lastObject,684,y,275,54,17,0x48688d,2);y+=54;if(s!=items.lastObject)box(363,y,618,1,0,0xc7ced8,0xc7ced8);}}
void art(int x,int y,int w,int h){shade(box(x-3,y-3,w+6,h+6,5,W,W));photo(w==574?9:8,x,y,w,h,3);}
void screen(int p){
 for(UIView*u in v.subviews)[u removeFromSuperview];
 box(0,0,1024,768,0,0xd8dce4,0xc4cad6);for(int i=0;i<1024;i+=5)box(i,0,1,768,0,0xc2cad6,0xc2cad6);
 box(0,0,1024,20,0,0x191919,0);t(@"iPad   ◉",8,0,120,20,-13,W,0);t(@"12:40",400,0,224,20,-13,W,1);t(@"98%  ▰",910,0,106,20,-13,W,2);
 glass(box(0,20,1024,44,0,0x9eb4d0,0x4d6b91));box(0,41,1024,2,0,0x889fbb,0x889fbb);
 linen(0,64,1024,704,.11);
 NSArray*names=@[@"Анна Соколова",@"Книжный клуб",@"Илья Смирнов",@"Мастерская",@"Елена Ким",@"Мир в кадре",@"Редакция",@"Никита Петров"];
 if(p==9){box(0,64,1024,704,0,0x647489,0x313d4e);linen(0,64,1024,704,.56);shade(box(291,152,442,444,16,W,0xe8edf3));glass(box(468,188,88,88,19,0x8ed2fc,0x245994));glyph(@"envelope.fill",481,208,62,48,W);t(@"Telegraph Classic",310,283,404,48,-29,D,1);t(@"Вход через Telegram",310,337,404,33,18,B,1);box(327,394,370,52,9,W,W);t(@"+7     Номер телефона",342,394,329,52,19,B,0);btn(@"Продолжить",327,466,370);t(@"Войти по QR-коду",320,516,384,40,17,0x2769aa,1);return;}
 int sel=(int[]){0,1,5,0,0,0,0,0,0,0,0,0}[p];
 BOOL contacts=p==4;
 t(contacts?@"Контакты":@"Чаты",73,20,174,44,-21,W,1);btn(@"Правка",7,26,66);btn(@"+",270,26,41);
 box(0,64,319,704,0,W,W);box(0,64,319,44,0,0xe2e7ec,0xadb9c9);box(9,71,301,30,15,W,0xf6f7f8);t(p==5?@"Книга":@"Поиск",21,71,275,30,16,0x778495,1);
 for(int i=0;i<8;i++){if(contacts&&(i==1||i==3||i==5||i==6))continue;int y=108+(contacts?(i==7?3:i/2):i)*76;BOOL on=i==sel&&p!=5&&p!=6&&p!=7;
 if(on)box(0,y,319,76,0,0x52a0ed,0x075ecb);icon(i,10,y+13);t(names[i],70,y+7,193,25,-16,on?W:D,0);if(!contacts)t(@[@"12:40",@"12:32",@"12:18",@"11:50",@"11:20",@"10:45",@"Вчера",@"Вчера"][i],254,y+7,57,25,13,on?W:0x4d78ad,2);
 t(contacts?@"мобильный":@[@"До встречи у фонтана!",@"Мария: Начнём в шесть?",@"Голосовое сообщение",@"Макет готов",@"Спасибо за фото!",@"Утро в горах",@"Обложка.pdf",@"Уже в пути"][i],70,y+32,216,32,14,on?W:0x677281,0);
 if(!contacts&&!on&&(i==1||i==5)){box(285,y+36,24,22,11,0x91a7c0,0x758ba5);t(i==1?@"3":@"8",285,y+36,24,22,-13,W,1);}box(0,y+75,320,1,0,0xcbd0d6,0xcbd0d6);}
 glass(box(0,716,320,52,0,0x35383d,0x010102));for(int i=0;i<4;i++){int c=(contacts?0:p==6?1:p==7?3:2)==i?0x5bc7ff:0xcccccc;if(c!=0xcccccc)box(i*80+3,719,74,46,5,0x696a70,0x252729);glyph(@[@"person.2.fill",@"folder.fill",@"bubble.left.and.bubble.right.fill",@"gearshape.fill"][i],i*80+24,720,32,26,c);t(@[@"Контакты",@"Папки",@"Чаты",@"Настройки"][i],i*80,747,80,18,-11,c,1);}
 if(contacts){t(@"4 контакта",0,422,319,40,17,B,1);btn(@"Добавить контакт",62,485,195);}box(319,20,1,748,0,0x52637c,0x52637c);
 t(@[@"Анна Соколова",@"Книжный клуб",@"Мир в кадре",@"Профиль",@"Контакт",@"Результаты поиска",@"Папки чатов",@"Настройки",@"Общие медиа",@"",@"Анна Соколова",@"Анна Соколова"][p],405,20,534,44,-20,W,1);btn((p<3||p==10)?@"Инфо":@"Готово",938,26,77);
 if(p==3||p==4){icon(0,376,111);t(@"Анна Соколова",443,106,400,32,-23,D,0);t(@"в сети",443,138,250,24,16,0x3270af,0);rows(@"Контакт",@[@"Имя пользователя|@anna_demo",@"Уведомления|Вкл.   ›",@"Общие медиа|24   ›"],193);rows(@"Действия",@[@"Написать сообщение|›",@"Поделиться контактом|›",@"Изменить контакт|›"],440);return;}
 if(p==5){rows(@"Чаты",@[@"Книжный клуб|3 новых   ›",@"Книга месяца|Канал   ›"],98);rows(@"Сообщения",@[@"Анна • Книга у меня|Сегодня   ›",@"Илья • Книга уже в печати|Вчера   ›",@"Редакция • Книга года|12 дек.   ›"],300);return;}
 if(p==6){rows(@"Мои папки",@[@"Все чаты|48   ›",@"Личные|16   ›",@"Работа|8   ›",@"Каналы|12   ›",@"Архив|4   ›"],97);rows(@"Управление",@[@"Создать папку|+ ",@"Изменить порядок|›"],455);return;}
 if(p==7){rows(@"Учётная запись",@[@"Алексей Ветров|Профиль   ›",@"Устройства|2   ›"],86);rows(@"Приложение",@[@"Уведомления и звуки|›",@"Конфиденциальность|›",@"Данные и память|›",@"Оформление|Классическое   ›",@"Размер текста|Средний   ›"],264);rows(@"Для первого iPad",@[@"Автозагрузка видео|Выкл.   ›",@"Лимит кеша|100 МБ   ›"],584);return;}
 if(p==8){art(350,96,644,335);rows(@"Файлы",@[@"Озеро • фотография|Сегодня   ›",@"Обложка.pdf|2,4 МБ   ›",@"Запись встречи.m4a|03:24   ›"],463);return;}
 box(320,64,704,704,0,0xc9d8e8,0xabbfd6);linen(320,64,704,650,.14);t(@"Сегодня, 12:15",402,76,540,30,-15,B,1);
 if(p==2){box(363,123,618,554,14,W,0xf3f5f8);t(@"Мир в кадре",385,135,500,35,-20,0x316394,0);art(385,183,574,308);t(@"Утро в горах",385,506,540,38,-23,D,0);t(@"Снег на вершинах и ни одного человека в кадре.\nЛучший свет — в первые минуты после рассвета.",385,546,566,64,18,D,0);t(@"♥  128       •       24 комментария",385,620,490,34,-16,B,0);t(@"10:45",861,620,90,34,14,B,2);btn(@"Отключить уведомления",540,709,264);return;}
 if(p==1){bubble(@"Мария Орлова\nКакую книгу обсудим в пятницу?",124,366,88,0,@"12:16");bubble(@"Предлагаю «Маленького принца».",233,346,66,1,@"12:19 ✓✓");bubble(@"Илья Смирнов\nЯ за! Принесу своё издание.",321,343,88,0,@"12:22");bubble(@"Мария Орлова\nНачнём в шесть?",429,277,88,0,@"12:32");bubble(@"Да, мне удобно.",544,218,68,1,@"12:34 ✓✓");}
 else {bubble(@"Привет! Идём сегодня гулять?",119,319,65,0,@"12:15");bubble(@"Да! Куда пойдём?",202,233,64,1,@"12:18 ✓✓");bubble(@"Смотри, куда можно поехать!",284,367,244,0,@"12:22");art(359,327,341,167);bubble(@"Красота! Давай в три у входа?",548,326,64,1,@"12:35 ✓✓");bubble(@"До встречи у фонтана!",628,266,65,0,@"12:40");}
 box(320,714,704,54,0,0xf4f6f9,0x93a6be);btn(@"+",330,725,43);box(384,725,509,33,16,W,W);t(@"Сообщение",400,725,450,33,16,0x9b9fa7,0);btn(@"Отправить",905,725,108);
 if(p==10){shade(box(331,436,280,270,13,0x55667c,0x162639));linen(337,442,268,258,.2);int y=449;for(NSString*s in @[@"Фото из альбома",@"Документ",@"Контакт",@"Геопозиция",@"Отмена"]){glass(box(343,y,256,43,7,W,0xc5cfde));t(s,343,y,256,43,-17,D,1);y+=50;}}
}
@interface App:UIResponder<UIApplicationDelegate>
@property(strong) UIWindow*window;
@end
@implementation App
-(BOOL)application:(UIApplication*)app didFinishLaunchingWithOptions:(NSDictionary*)opts{
 self.window=[[UIWindow alloc]initWithFrame:UIScreen.mainScreen.bounds];UIViewController*vc=[UIViewController new];self.window.rootViewController=vc;v=[[UIView alloc]initWithFrame:R(0,0,1024,768)];[vc.view addSubview:v];[self.window makeKeyAndVisible];
 dispatch_async(dispatch_get_main_queue(),^{
 NSString*d=NSSearchPathForDirectoriesInDomains(NSDocumentDirectory,NSUserDomainMask,YES).firstObject;
 for(int i=0;i<11;i++)@autoreleasepool{screen(i);[v layoutIfNeeded];UIGraphicsBeginImageContextWithOptions(v.bounds.size,YES,1);[v.layer renderInContext:UIGraphicsGetCurrentContext()];[UIImagePNGRepresentation(UIGraphicsGetImageFromCurrentImageContext()) writeToFile:[NSString stringWithFormat:@"%@/%02d.png",d,i+1] atomically:YES];UIGraphicsEndImageContext();}
 [@"ok" writeToFile:[d stringByAppendingPathComponent:@"ready"] atomically:YES encoding:NSUTF8StringEncoding error:nil];});return YES;}
@end
int main(int argc,char**argv){@autoreleasepool{return UIApplicationMain(argc,argv,nil,@"App");}}
END
#!/bin/bash
set -euo pipefail
xcodebuild -version
sdk=$(xcrun --sdk iphonesimulator --show-sdk-path)
xcrun simctl list devices available -j > devices.json
udid=$(python3 -c 'import json; print(next(d["udid"] for k,ds in reversed(list(json.load(open("devices.json"))["devices"].items())) if "iOS" in k for d in ds if "iPad" in d["name"] and d["isAvailable"]))')
echo "iPad Simulator $udid"
mkdir -p Telegraph.app captures
cp Info.plist Telegraph.app/
fetch_photo(){
 curl -fsSL --retry 2 --max-time 25 "https://images.unsplash.com/photo-$2?w=$3&h=$4&fit=crop&crop=faces&fm=jpg&q=85" -o "Telegraph.app/pic$1.jpg"
 sips -g pixelWidth "Telegraph.app/pic$1.jpg"
}
fetch_photo 0 1494790108377-be9c29b29330 160 160
fetch_photo 2 1500648767791-00dcc994a43e 160 160
fetch_photo 4 1534528741775-53994a69daeb 160 160
fetch_photo 7 1506794778202-cad84cf45f1d 160 160
fetch_photo 8 1470770841072-f978cf4d019e 960 500
fetch_photo 9 1464822759023-fed622ff2c3b 960 520
xcrun --sdk iphonesimulator clang -isysroot "$sdk" -target "$(uname -m)-apple-ios15.0-simulator" -fobjc-arc -Wno-deprecated-declarations -framework UIKit -framework Foundation -framework QuartzCore -framework CoreGraphics main.m -o Telegraph.app/Telegraph
codesign --force --sign - Telegraph.app
xcrun simctl boot "$udid" || true
for i in {1..60}; do if xcrun simctl install "$udid" Telegraph.app; then break; fi; sleep 3; done
for i in {1..20}; do if xcrun simctl launch "$udid" kz.telegraph.preview --capture; then break; fi; sleep 3; done
docs="$(xcrun simctl get_app_container "$udid" kz.telegraph.preview data)/Documents"
for i in {1..60}; do if test -f "$docs/ready"; then break; fi; sleep 1; done
ls -lh "$docs"
test -f "$docs/ready"
cp "$docs/"*.png captures/

