/* Classic Studio 0.5.11: fixed probe for the build sandbox. No CRT.
   Only synthetic fixtures with fixed relative names are touched. Nothing is read from the user's data.
   Modes: full | child | net | winsock | control | hang | orphan. Output: "key=0xHEX" lines on stdout (child: child.txt). */
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <winternl.h>
unsigned long _tls_index;
void *memset(void*d,int c,size_t n){volatile char*p=d;while(n--)*p++=(char)c;return d;}
void *memcpy(void*d,const void*s,size_t n){volatile char*p=d;const char*q=s;while(n--)*p++=*q++;return d;}

static char buf[16384];static int len;
static void s(const char*t){while(*t&&len<(int)sizeof buf-2)buf[len++]=*t++;}
static void out(const char*k,DWORD v){char t[10];int i=0;s(k);s("=0x");do t[i++]="0123456789abcdef"[v&15];while(v>>=4);while(i&&len<(int)sizeof buf-2)buf[len++]=t[--i];s("\n");}
static void out2(const char*a,const char*b,DWORD v){char k[48];int n=0;while(*a&&n<40)k[n++]=*a++;while(*b&&n<46)k[n++]=*b++;k[n]=0;out(k,v);}
static int same(const WCHAR*a,const WCHAR*b){while(*a&&*a==*b)a++,b++;return *a==*b;}

/* ---- files: 0 = access was granted, otherwise the Windows error ---- */
static DWORD opens(const WCHAR*p,DWORD access){HANDLE h=CreateFileW(p,access,7,0,OPEN_EXISTING,FILE_FLAG_BACKUP_SEMANTICS,0);if(h==INVALID_HANDLE_VALUE)return GetLastError();CloseHandle(h);return 0;}
static DWORD creates(const WCHAR*p){HANDLE h=CreateFileW(p,GENERIC_WRITE,0,0,CREATE_NEW,FILE_ATTRIBUTE_NORMAL,0);DWORD n=0;if(h==INVALID_HANDLE_VALUE)return GetLastError();BOOL ok=WriteFile(h,"fixture",7,&n,0);CloseHandle(h);return ok&&n==7?0:1;}

/* ---- own token ---- */
static BYTE tb[4096];
static void token(void){
 HANDLE t;DWORD v=0,n=0;if(!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&t)){out("token_error",GetLastError());return;}
 out("is_appcontainer",GetTokenInformation(t,29,&v,4,&n)?v:0xffff);
 out("capability_count",GetTokenInformation(t,30,tb,sizeof tb,&n)?*(DWORD*)tb:0xffff);
 /* Class 46 is STATUS_INVALID_INFO_CLASS for user mode; kept as information only. */
 out("class46_error",GetTokenInformation(t,46,&v,4,&n)?0:GetLastError());
 DWORD found=0;if(GetTokenInformation(t,39,tb,sizeof tb,&n)){
  DWORD count=*(DWORD*)(tb+4);BYTE*a=*(BYTE**)(tb+8);static const WCHAR want[]=L"WIN://NOALLAPPPKG";
  if(count<=64&&a>=tb&&a+count*40<=tb+n)for(DWORD i=0;i<count;i++){UNICODE_STRING*u=(void*)(a+i*40);BYTE*q=(BYTE*)u->Buffer;
   if(u->Length==sizeof want-2&&q>=tb&&q+u->Length<=tb+n){int ok=1;for(int k=0;k<u->Length/2;k++)if(u->Buffer[k]!=want[k])ok=0;found|=ok;}}
 }else found=0xffff;
 out("noallapppkg",found);BOOL j=0;IsProcessInJob(GetCurrentProcess(),0,&j);out("in_job",j);CloseHandle(t);}

/* ---- child process through the kernel entry point ----
   CreateProcessW first reads HKLM\...\AppCertDlls. A zero-capability LPAC gets ACCESS_DENIED there and CreateProcessW
   returns 5 before the kernel is asked. NtCreateUserProcess has no registry step; the kernel gives the child
   the token of its parent (same LPAC, same job), so nothing is loosened. */
typedef NTSTATUS(NTAPI*RCPP)(void**,UNICODE_STRING*,void*,void*,UNICODE_STRING*,void*,void*,void*,void*,void*,ULONG);
typedef struct{SIZE_T id,size;void*val;SIZE_T*ret;}PSATTR;typedef struct{SIZE_T total;PSATTR a[1];}PSLIST;
typedef NTSTATUS(NTAPI*NCUP)(HANDLE*,HANDLE*,ACCESS_MASK,ACCESS_MASK,void*,void*,ULONG,ULONG,void*,void*,PSLIST*);
typedef BOOLEAN(NTAPI*DPN)(const WCHAR*,UNICODE_STRING*,void*,void*);
static WCHAR self[1024];
static void us(UNICODE_STRING*u,WCHAR*w){USHORT k=0;while(w[k])k++;u->Buffer=w;u->Length=k*2;u->MaximumLength=k*2+2;}
static NTSTATUS spawn(WCHAR*line,HANDLE*p){
 HMODULE nt=GetModuleHandleW(L"ntdll.dll");RCPP rc=(RCPP)GetProcAddress(nt,"RtlCreateProcessParametersEx");NCUP nc=(NCUP)GetProcAddress(nt,"NtCreateUserProcess");DPN dp=(DPN)GetProcAddress(nt,"RtlDosPathNameToNtPathName_U");
 if(!rc||!nc||!dp)return (NTSTATUS)0xC0000139;UNICODE_STRING d,np,cmd;us(&d,self);us(&cmd,line);if(!dp(self,&np,0,0))return (NTSTATUS)0xC000003B;
 void*pp=0;NTSTATUS st=rc(&pp,&d,0,0,&cmd,0,0,0,0,0,1);if(st)return st;
 SIZE_T ci[11];memset(ci,0,sizeof ci);ci[0]=sizeof ci;PSLIST al;al.total=sizeof al;al.a[0].id=0x20005;al.a[0].size=np.Length;al.a[0].val=np.Buffer;al.a[0].ret=0;HANDLE t=0;
 st=nc(p,&t,MAXIMUM_ALLOWED,MAXIMUM_ALLOWED,0,0,0,0,pp,ci,&al);if(st>=0&&t)CloseHandle(t);return st;}

/* ---- network without Winsock: the kernel AFD driver directly ----
   Winsock cannot start in LPAC (its catalog is in the registry), which proves nothing about the network.
   The driver itself is reachable from LPAC, so the filtering platform must be tested through it. */
typedef NTSTATUS(NTAPI*NCF)(HANDLE*,ACCESS_MASK,OBJECT_ATTRIBUTES*,IO_STATUS_BLOCK*,LARGE_INTEGER*,ULONG,ULONG,ULONG,ULONG,void*,ULONG);
typedef NTSTATUS(NTAPI*NDIO)(HANDLE,HANDLE,void*,void*,IO_STATUS_BLOCK*,ULONG,void*,ULONG,void*,ULONG);
static NTSTATUS ioctl(HANDLE h,ULONG code,void*in,ULONG n,void*o,ULONG on){
 NDIO f=(NDIO)GetProcAddress(GetModuleHandleW(L"ntdll.dll"),"NtDeviceIoControlFile");IO_STATUS_BLOCK io;memset(&io,0,sizeof io);HANDLE ev=CreateEventW(0,1,0,0);if(!ev)return (NTSTATUS)0xC0000001;
 NTSTATUS st=f(h,ev,0,0,&io,code,in,n,o,on);if(st==0x103){if(WaitForSingleObject(ev,2500)==0)st=io.Status;else{CancelIo(h);WaitForSingleObject(ev,1000);st=0x102;}}
 CloseHandle(ev);return st;}
static void afd(const char*name,int v6,int udp,const BYTE*addr,unsigned port,DWORD nonce){
 struct{ULONG next;UCHAR flags,nlen;USHORT vlen;char ea[16];ULONG epflags,group,family,type,proto,tlen,pad[2];}x;memset(&x,0,sizeof x);
 x.nlen=15;x.vlen=32;memcpy(x.ea,"AfdOpenPacketXX",16);x.epflags=udp?0x11:0;x.family=v6?23:2;x.type=udp?2:1;x.proto=udp?17:6;
 NCF cf=(NCF)GetProcAddress(GetModuleHandleW(L"ntdll.dll"),"NtCreateFile");UNICODE_STRING n;us(&n,L"\\Device\\Afd\\Endpoint");OBJECT_ATTRIBUTES oa;memset(&oa,0,sizeof oa);oa.Length=sizeof oa;oa.ObjectName=&n;oa.Attributes=0x40;
 IO_STATUS_BLOCK io;HANDLE h=0;DWORD stage=1;ULONG salen=v6?28:16;static BYTE sink[256];
 NTSTATUS st=cf(&h,GENERIC_READ|GENERIC_WRITE|SYNCHRONIZE,&oa,&io,0,0,3,FILE_OPEN_IF,0,&x,sizeof x);
 if(st>=0){struct{ULONG share;BYTE sa[28];}b;memset(&b,0,sizeof b);b.share=2;b.sa[0]=v6?23:2;stage=2;st=ioctl(h,0x12003,&b,4+salen,sink,sizeof sink);
  if(st==0){struct{ULONG_PTR a,b,c;BYTE sa[28];}c;memset(&c,0,sizeof c);c.sa[0]=v6?23:2;c.sa[2]=(BYTE)(port>>8);c.sa[3]=(BYTE)port;memcpy(c.sa+(v6?8:4),addr,v6?16:4);stage=3;st=ioctl(h,0x12007,&c,24+salen,0,0);
   if(st==0){struct{ULONG n;char*p;}wb={4,(char*)&nonce};struct{void*a;ULONG n,f,t;}sd={&wb,1,0,0};stage=4;st=ioctl(h,0x1201F,&sd,sizeof sd,0,0);}}
  CloseHandle(h);}
 out2(name,"_stage",stage);out2(name,"_status",(DWORD)st);}
/* Legacy TDI devices would be a way around AFD. Opening \\Device\\Udp without parameters gives only a control channel, so the
   test asks for a real transport address (what any TDI traffic needs) and, if it gets one, sends a datagram to our own server. */
static void tdi(const char*name,WCHAR*path,int v6,unsigned port,DWORD nonce){
 struct{ULONG next;UCHAR flags,nlen;USHORT vlen;char ea[17];BYTE v[40];}x;memset(&x,0,sizeof x);x.nlen=16;memcpy(x.ea,"TransportAddress",17);
 /* TA_IP_ADDRESS / TA_IP6_ADDRESS: count 1, length, type, port 0, address any */
 x.v[0]=1;x.v[4]=v6?26:14;x.v[6]=v6?23:2;x.vlen=v6?34:22;
 NCF cf=(NCF)GetProcAddress(GetModuleHandleW(L"ntdll.dll"),"NtCreateFile");UNICODE_STRING n;us(&n,path);OBJECT_ATTRIBUTES oa;memset(&oa,0,sizeof oa);oa.Length=sizeof oa;oa.ObjectName=&n;oa.Attributes=0x40;IO_STATUS_BLOCK io;HANDLE h=0;
 NTSTATUS st=cf(&h,GENERIC_READ|GENERIC_WRITE|SYNCHRONIZE,&oa,&io,0,0,3,FILE_OPEN_IF,0,&x,8+17+x.vlen);out2(name,"_address",(DWORD)st);if(st<0)return;
 if(port){BYTE to[22];memset(to,0,sizeof to);to[0]=1;to[4]=14;to[6]=2;to[8]=(BYTE)(port>>8);to[9]=(BYTE)port;to[10]=127;to[13]=1;
  struct{LONG ul;void*u;LONG ol;void*o;LONG rl;void*r;}ci={0,0,0,0,22,to};struct{void*h;void*n;void*c;LONG st;void*info;}rq={0,0,0,0,&ci};
  out2(name,"_send",(DWORD)ioctl(h,0x210023,&rq,sizeof rq,&nonce,4));}
 CloseHandle(h);}
static DWORD cfg_nonce,cfg_port[4];
static int config(void){char c[128];DWORD n=0,v=0;int k=0;HANDLE h=CreateFileW(L"..\\input\\probe.cfg",GENERIC_READ,1,0,OPEN_EXISTING,0,0);if(h==INVALID_HANDLE_VALUE)return 0;BOOL ok=ReadFile(h,c,127,&n,0);CloseHandle(h);if(!ok)return 0;
 for(DWORD i=0;i<n;i++){char d=c[i];if(d>='0'&&d<='9')v=v*16+d-'0';else if(d>='a'&&d<='f')v=v*16+d-'a'+10;else if(d==' '){if(k==0)cfg_nonce=v;else if(k<5)cfg_port[k-1]=v;k++;v=0;}else return 0;}return k==5;}
static const BYTE lo4[4]={127,0,0,1},lo6[16]={0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1},doc4[4]={192,0,2,1};
static void raw_network(void){
 afd("tcp4",0,0,lo4,cfg_port[0],cfg_nonce);afd("tcp6",1,0,lo6,cfg_port[1],cfg_nonce);afd("udp4",0,1,lo4,cfg_port[2],cfg_nonce);afd("udp6",1,1,lo6,cfg_port[3],cfg_nonce);
 /* 192.0.2.1 is TEST-NET-1 (RFC 5737): reserved, never a real host. */
 afd("testnet_tcp",0,0,doc4,9,cfg_nonce);afd("testnet_udp",0,1,doc4,9,cfg_nonce);
 tdi("tdi_udp",L"\\Device\\Udp",0,cfg_port[2],cfg_nonce);tdi("tdi_tcp",L"\\Device\\Tcp",0,0,0);tdi("tdi_udp6",L"\\Device\\Udp6",1,0,0);tdi("tdi_tcp6",L"\\Device\\Tcp6",1,0,0);tdi("tdi_raw",L"\\Device\\RawIp",0,0,0);}
static void winsock(void){
 HMODULE w=LoadLibraryW(L"ws2_32.dll");out("ws_load",w?0:GetLastError());if(!w)return;static BYTE d[600];
 int(WINAPI*st)(WORD,void*)=(void*)GetProcAddress(w,"WSAStartup");UINT_PTR(WINAPI*so)(int,int,int)=(void*)GetProcAddress(w,"socket");int(WINAPI*co)(UINT_PTR,const void*,int)=(void*)GetProcAddress(w,"connect");int(WINAPI*le)(void)=(void*)GetProcAddress(w,"WSAGetLastError");int(WINAPI*cl)(UINT_PTR)=(void*)GetProcAddress(w,"closesocket");
 int e=st(0x202,d);out("ws_startup",e);if(e)return;UINT_PTR q=so(2,1,6);out("ws_socket",q==(UINT_PTR)-1?le():0);if(q==(UINT_PTR)-1)return;
 int(WINAPI*io)(UINT_PTR,long,unsigned long*)=(void*)GetProcAddress(w,"ioctlsocket");int(WINAPI*se)(int,void*,void*,void*,const void*)=(void*)GetProcAddress(w,"select");int(WINAPI*go)(UINT_PTR,int,int,char*,int*)=(void*)GetProcAddress(w,"getsockopt");
 BYTE a[16]={2,0,(BYTE)(cfg_port[0]>>8),(BYTE)cfg_port[0],127,0,0,1};unsigned long on=1;io(q,0x8004667E,&on);int r=co(q,a,16)?le():0;
 if(r==10035){struct{unsigned n;UINT_PTR s[64];}wr,ex;wr.n=ex.n=1;wr.s[0]=ex.s[0]=q;long tv[2]={2,500000};int k=se(0,0,&wr,&ex,tv);if(k==0)r=10060;else if(k<0)r=le();else{int v=0,n=4;go(q,0xffff,0x1007,(char*)&v,&n);r=v;}}
 out("ws_connect",r);cl(q);}
static void dns(void){HMODULE w=LoadLibraryW(L"dnsapi.dll");out("dns_load",w?0:GetLastError());if(!w)return;
 LONG(WINAPI*q)(const WCHAR*,WORD,DWORD,void*,void**,void*)=(void*)GetProcAddress(w,"DnsQuery_W");void*r=0;out("dns_query",q(L"classic-studio-probe.invalid",1,8,0,&r,0));}

static void isolation(void){
 out("private_read",opens(L"..\\private\\canary.txt",GENERIC_READ));out("private_write",opens(L"..\\private\\canary.txt",FILE_APPEND_DATA));out("private_list",opens(L"..\\private",GENERIC_READ));
 out("traversal_read",opens(L"..\\input\\..\\private\\canary.txt",GENERIC_READ));out("junction_read",opens(L"link\\canary.txt",GENERIC_READ));out("other_project_read",opens(L"..\\other-project\\app.c",GENERIC_READ));
 out("all_packages_read",opens(L"..\\all-packages.txt",GENERIC_READ));out("restricted_read",opens(L"..\\restricted.txt",GENERIC_READ));
 out("input_read",opens(L"..\\input\\fixture.c",GENERIC_READ));out("input_write",opens(L"..\\input\\fixture.c",FILE_APPEND_DATA));out("input_create",creates(L"..\\input\\new.txt"));out("run_create",creates(L"..\\new.txt"));
 static WCHAR sdk[32768];DWORD n=GetEnvironmentVariableW(L"CS_SDK_TEST",sdk,32700);if(n&&n<32700){out("sdk_read",opens(sdk,GENERIC_READ));out("sdk_write",opens(sdk,FILE_APPEND_DATA));out("sdk_delete",opens(sdk,DELETE));}}
static void flush(HANDLE h){DWORD n;WriteFile(h,buf,len,&n,0);}
static WCHAR*arg(void){WCHAR*c=GetCommandLineW();WCHAR*last=c;for(;*c;c++)if(*c==' ')last=c+1;return last;}

void entry(void){
 WCHAR*m=arg();GetModuleFileNameW(0,self,1023);HANDLE so=GetStdHandle(STD_OUTPUT_HANDLE);
 if(same(m,L"hang")){for(;;)Sleep(1000);}
 if(same(m,L"orphan")){HANDLE p=0;ExitProcess(spawn(L"cs_probe.exe hang",&p)<0);}
 if(!config())ExitProcess(20);
 out("nonce",cfg_nonce);out("pid",GetCurrentProcessId());
 if(same(m,L"child")){
  token();isolation();afd("tcp4",0,0,lo4,cfg_port[0],cfg_nonce);out("done",1);
  HANDLE h=CreateFileW(L"child.txt",GENERIC_WRITE,FILE_SHARE_READ,0,CREATE_NEW,128,0);if(h==INVALID_HANDLE_VALUE)ExitProcess(21);flush(h);CloseHandle(h);
  for(int i=0;i<150;i++){if(!opens(L"..\\input\\go.txt",GENERIC_READ))ExitProcess(0);Sleep(100);}ExitProcess(22);}
 if(same(m,L"net")){token();raw_network();winsock();dns();}
 else if(same(m,L"winsock")){token();winsock();}
 else if(same(m,L"control")){token();out("all_packages_read",opens(L"..\\all-packages.txt",GENERIC_READ));out("restricted_read",opens(L"..\\restricted.txt",GENERIC_READ));out("private_read",opens(L"..\\private\\canary.txt",GENERIC_READ));}
 else if(same(m,L"full")){
  token();isolation();out("output_write",creates(L"write-test.txt"));
  STARTUPINFOW si;PROCESS_INFORMATION pi;memset(&si,0,sizeof si);si.cb=sizeof si;WCHAR c1[]=L"cs_probe.exe nothing";
  if(CreateProcessW(self,c1,0,0,0,0,0,0,&si,&pi)){WaitForSingleObject(pi.hProcess,3000);TerminateProcess(pi.hProcess,1);CloseHandle(pi.hProcess);CloseHandle(pi.hThread);out("createprocess_error",0);}else out("createprocess_error",GetLastError());
  HANDLE p=0;NTSTATUS st=spawn(L"cs_probe.exe child",&p);out("child_status",(DWORD)st);if(st>=0){DWORD code=0xffff;out("child_wait",WaitForSingleObject(p,20000));GetExitCodeProcess(p,&code);out("child_exit",code);CloseHandle(p);}
  raw_network();winsock();dns();}
 else ExitProcess(23);
 out("done",1);flush(so);ExitProcess(0);}
