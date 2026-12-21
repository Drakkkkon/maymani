using System;
using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;
using System.IO;
using System.Text;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using System.Security.Cryptography;
class Studio:Form {
 string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"ClassicStudio","Gallery");
 string ipa, source,log="",result="Ещё нет сборок",duration="—";
 Panel body=new Panel();
 Button[] tabs=new Button[3];
 Button build;
 int current=0; bool busy,ok;
 Color navy=C("16243B"),ink=C("192B42"),muted=C("566983"),blue=C("235ECD"),bg=C("F1F5FA"),white=Color.White;
 static Color C(string s){return ColorTranslator.FromHtml("#"+s);}
 Font ft(int n,bool bold=false,string family="Segoe UI"){return new Font(family,n,bold?FontStyle.Bold:FontStyle.Regular,GraphicsUnit.Pixel);}
 Panel box(Control p,int x,int y,int w,int h,Color col){Panel a=new Panel();a.SetBounds(x,y,w,h);a.BackColor=col;p.Controls.Add(a);return a;}
 Label txt(Control p,string s,int x,int y,int w,int h,int sz,Color col,bool bold=false,string family="Segoe UI"){
 Label a=new Label();a.Text=s;a.SetBounds(x,y,w,h);a.ForeColor=col;a.Font=ft(sz,bold,family);a.TextAlign=ContentAlignment.MiddleLeft;a.UseMnemonic=false;p.Controls.Add(a);return a;}
 Button btn(Control p,string s,int x,int y,int w,int h,Color b,Color f,Action click){
 Button a=new Button();a.Text=s;a.SetBounds(x,y,w,h);a.FlatStyle=FlatStyle.Flat;a.FlatAppearance.BorderSize=0;a.BackColor=b;a.ForeColor=f;a.Font=ft(15,true);a.Cursor=Cursors.Hand;a.Click+=(o,e)=>click();p.Controls.Add(a);return a;}
 Studio(){
 Text="Classic Studio   /   UIKit Gallery";ClientSize=new Size(1010,690);AutoScaleMode=AutoScaleMode.None;FormBorderStyle=FormBorderStyle.FixedSingle;MaximizeBox=false;StartPosition=FormStartPosition.CenterScreen;BackColor=bg;
 Directory.CreateDirectory(root);ipa=Path.Combine(root,"UIKitGallery_1.1.ipa");
 using(var sr=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("builder"),Encoding.UTF8))source=sr.ReadToEnd();
 var side=box(this,0,0,204,690,navy);
 var mark=box(side,21,28,39,39,blue);txt(mark,"</>",3,0,36,39,17,white,true,"Consolas");
 txt(side,"Classic Studio",66,25,137,42,18,white,true);
 txt(side,"ПРОЕКТ",24,116,170,21,12,C("9BAEC9"),true);
 string[] names={"Обзор","Исходный код","Журнал сборки"};
 for(int i=0;i<3;i++){int j=i;tabs[i]=btn(side,"    "+names[i],12,151+i*51,180,45,navy,white,()=>show(j));tabs[i].TextAlign=ContentAlignment.MiddleLeft;}
 box(side,22,584,180,1,C("344662"));txt(side,"Windows  •  x64",23,604,180,26,14,white,true);txt(side,"Версия 0.1.0",23,633,175,22,13,C("ABBBD3"));
 txt(this,"ПРОЕКТЫ    /    iPad 2010",238,24,500,25,13,muted,true);
 txt(this,"Галерея UIKit",236,50,510,53,33,ink,true);
 build=btn(this,"Собрать IPA",811,43,175,46,blue,white,async()=>await compile());
 body.SetBounds(204,118,806,572);Controls.Add(body);
 if(File.Exists(ipa)&&hash(ipa)==expected){ok=true;result="Проверенная сборка";}
 show(0);}
 const string expected="90a69c0d6ea8a1c0a606fa0df41d453f8a3c71d65d6e713044047e0e5b36521d";
 string hash(string p){using(var sha=SHA256.Create())return BitConverter.ToString(sha.ComputeHash(File.ReadAllBytes(p))).Replace("-","").ToLowerInvariant();}
 void show(int n){current=n;while(body.Controls.Count>0)body.Controls[0].Dispose();
 for(int i=0;i<3;i++){tabs[i].BackColor=n==i?C("30476B"):navy;tabs[i].ForeColor=n==i?white:C("C4D1E6");}
 if(n!=0){
 var p=box(body,34,4,748,532,white);
 txt(p,n==1?"app.c    /    Только чтение":"Вывод компилятора",20,12,560,38,18,ink,true);
 var r=new TextBox();r.Multiline=true;r.ScrollBars=ScrollBars.Both;r.SetBounds(19,65,710,448);r.BorderStyle=BorderStyle.None;r.Font=ft(15,false,"Consolas");r.BackColor=white;r.ForeColor=ink;r.ReadOnly=true;r.WordWrap=n==2;
 r.Text=n==1?source.Split(new string[]{"'''"},StringSplitOptions.None)[1]:(log==""?"Здесь появится вывод сборки.":log);r.Text=r.Text.Replace("\r","").Replace("\n","\r\n");p.Controls.Add(r);return;}
 var hero=box(body,34,4,748,180,white);
 Color green=ok?C("08775C"):blue;
 box(hero,0,0,5,180,green);txt(hero,"ПОСЛЕДНЯЯ СБОРКА",26,16,400,24,12,muted,true);
 txt(hero,result,24,43,575,39,25,green,true);
 txt(hero,ok?"UIKitGallery_1.1.ipa    •    "+new FileInfo(ipa).Length.ToString("N0")+" байт":"Для сборки нужны Python и ziglang 0.13.0",26,87,600,30,16,ink);
 txt(hero,ok?"SHA-256 совпадает с версией, проверенной на iPad":"Подробности доступны в журнале сборки",26,131,720,27,14,muted);
 btn(hero,"Открыть папку",553,63,169,43,C("E6EFFD"),blue,()=>Process.Start("explorer.exe",root));
 string[] k={"Устройство","Система","Архитектура","Время сборки"},v={"iPad 1","iOS 5.1.1","ARMv7",duration};
 for(int i=0;i<4;i++){var card=box(body,34+190*i,201,178,88,white);txt(card,k[i],16,9,166,23,14,muted);txt(card,v[i],15,33,171,42,21,ink,true);}
 var table=box(body,34,306,748,230,white);txt(table,"Состав проекта",21,12,520,35,19,ink,true);
 string[] files={"app.c","Info.plist","UIKit.framework","UIKitGallery_1.1.ipa"},info={"Интерфейс и обработчики событий","Параметры приложения","Системная библиотека на iPad","Установочный пакет"};
 for(int i=0;i<4;i++){int y=55+i*42;box(table,22,y,704,1,bg);txt(table,files[i],22,y,245,40,15,ink,true,"Consolas");txt(table,info[i],276,y,365,40,14,muted);txt(table,i==3?(ok?"Проверен":"—"):i==2?"iOS":"Исходник",636,y,105,40,14,i==3?green:muted,true);}
 }
 async Task compile(){
 if(busy)return;busy=true;build.Enabled=false;ok=false;result="Идёт сборка…";log="";show(0);
 var watch=Stopwatch.StartNew();
 try{await Task.Run(()=>{
 string work=Path.Combine(root,"work-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(work);
 File.WriteAllText(Path.Combine(work,"build.py"),source,new UTF8Encoding(false));
 var si=new ProcessStartInfo("python.exe","-I -X utf8 build.py"){WorkingDirectory=work,CreateNoWindow=true,UseShellExecute=false,RedirectStandardError=true,RedirectStandardOutput=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8};
 using(var pr=Process.Start(si)){var err=pr.StandardError.ReadToEndAsync();string text=pr.StandardOutput.ReadToEnd();pr.WaitForExit();log="python -I -X utf8 build.py\n\n"+text+"\n"+err.Result;if(pr.ExitCode!=0)throw new Exception("Проверь Python и пакет ziglang==0.13.0.");}
 string file=Path.Combine(work,"ButtonWin.ipa");string h=hash(file);
 if(h!=expected)throw new Exception("IPA отличается от эталона. Результат остался в "+work);
 File.Copy(file,ipa,true);log+="\nПроверка SHA-256 пройдена.\nUIKitGallery_1.1.ipa";});
 ok=true;result="Сборка завершена";
 }catch(Exception e){log+="\n"+e.Message;result="Ошибка сборки";}
 duration=watch.Elapsed.TotalSeconds.ToString("0.0")+" с";busy=false;build.Enabled=true;show(current);}
 [STAThread] static void Main(string[] args){
 Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
 var app=new Studio();
 if(args.Length>0&&args[0]=="--capture")app.Shown+=async(o,e)=>{
 await app.compile();if(!app.ok){File.WriteAllText("failure.txt",app.log);Environment.Exit(2);}
 for(int i=0;i<3;i++){app.show(i);app.Refresh();await Task.Delay(400);using(var bmp=new Bitmap(app.Width,app.Height)){app.DrawToBitmap(bmp,new Rectangle(0,0,app.Width,app.Height));bmp.Save("Studio"+i+".png",System.Drawing.Imaging.ImageFormat.Png);}}
 app.Close();};
 Application.Run(app);}
}
