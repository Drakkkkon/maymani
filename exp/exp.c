#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <winternl.h>
#include <winsock2.h>
void *memset(void*d,int c,size_t n){volatile char*p=d;while(n--)*p++=c;return d;}
void *memcpy(void*d,const void*s,size_t n){volatile char*p=d;const char*q=s;while(n--)*p++=*q++;return d;}
unsigned long _tls_index;
static char buf[60000];static int L;
static void s(const char*t){while(*t)buf[L++]=*t++;}
static void n(unsigned v){char t[12];int i=0;do t[i++]="0123456789abcdef"[v&15];while(v>>=4);s("0x");while(i)buf[L++]=t[--i];}
static void line(const char*k,DWORD v){s(k);s("=");n(v);s("\n");}
static int has(WCHAR*c,char k){for(;*c;c++)if(c[0]==' '&&c[1]=='-'&&c[2]==k)return 1;return 0;}
static void spawn(const char*name,const WCHAR*app,DWORD flags,WCHAR*cwd,SECURITY_ATTRIBUTES*sa,WCHAR*desk){
 STARTUPINFOW si={0};PROCESS_INFORMATION pi={0};WCHAR cmd[]=L"x.exe -c";si.cb=sizeof si;si.lpDesktop=desk;DWORD c=0;
 if(!CreateProcessW(app,cmd,sa,sa,0,flags,0,cwd,&si,&pi)){line(name,GetLastError());return;}
 DWORD w=WaitForSingleObject(pi.hProcess,8000);if(w)TerminateProcess(pi.hProcess,99);GetExitCodeProcess(pi.hProcess,&c);s(name);s(" CREATED exit ");line("",c);}
typedef NTSTATUS(NTAPI*RCPP)(void**,UNICODE_STRING*,UNICODE_STRING*,UNICODE_STRING*,UNICODE_STRING*,void*,UNICODE_STRING*,UNICODE_STRING*,UNICODE_STRING*,UNICODE_STRING*,ULONG);
typedef struct{SIZE_T a,size;void*val;SIZE_T*ret;}PA;typedef struct{SIZE_T total;PA a[1];}PAL;
typedef NTSTATUS(NTAPI*NCUP)(HANDLE*,HANDLE*,ACCESS_MASK,ACCESS_MASK,void*,void*,ULONG,ULONG,void*,void*,PAL*);
typedef BOOLEAN(NTAPI*DPN)(const WCHAR*,UNICODE_STRING*,void*,void*);
static void us(UNICODE_STRING*u,WCHAR*w){int k=0;while(w[k])k++;u->Buffer=w;u->Length=k*2;u->MaximumLength=k*2+2;}
static void ntspawn(const char*name,WCHAR*path,ACCESS_MASK pa,ACCESS_MASK ta){
 HMODULE nt=GetModuleHandleW(L"ntdll.dll");RCPP rc=(RCPP)GetProcAddress(nt,"RtlCreateProcessParametersEx");NCUP nc=(NCUP)GetProcAddress(nt,"NtCreateUserProcess");DPN dp=(DPN)GetProcAddress(nt,"RtlDosPathNameToNtPathName_U");
 UNICODE_STRING d,np,cmd;us(&d,path);us(&cmd,L"x.exe -c");if(!dp(path,&np,0,0)){line(name,1);return;}
 void*pp=0;NTSTATUS st=rc(&pp,&d,0,0,&cmd,0,0,0,0,0,1);if(st){line("rtlparams",st);return;}
 SIZE_T ci[16];memset(ci,0,sizeof ci);ci[0]=88;PAL al;al.total=sizeof al;al.a[0].a=0x20005;al.a[0].size=np.Length;al.a[0].val=np.Buffer;al.a[0].ret=0;
 HANDLE p=0,t=0;st=nc(&p,&t,pa,ta,0,0,0,0,pp,ci,&al);
 if(st<0){s(name);s(" state ");n((unsigned)(ci[1]));line(" ntstatus",st);return;}
 DWORD c=0;if(WaitForSingleObject(p,8000))NtClose(p);else GetExitCodeProcess(p,&c);s(name);line(" CREATED exit",c);}
static void key(const char*nm,const WCHAR*k){HKEY h;DWORD e=RegOpenKeyExW(HKEY_LOCAL_MACHINE,k,0,KEY_READ,&h);line(nm,e);if(!e)RegCloseKey(h);}
static void file(const char*nm,const WCHAR*f,DWORD a){HANDLE h=CreateFileW(f,a,7,0,3,FILE_FLAG_BACKUP_SEMANTICS,0);line(nm,h==INVALID_HANDLE_VALUE?GetLastError():0);if(h!=INVALID_HANDLE_VALUE)CloseHandle(h);}
void entry(void){
 WCHAR*c=GetCommandLineW();if(has(c,'c'))ExitProcess(42);
 static WCHAR self[600];GetModuleFileNameW(0,self,600);
 HANDLE tk;OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&tk);DWORD v=0,r=0;
 line("class46",GetTokenInformation(tk,46,&v,4,&r)?v:GetLastError());static BYTE tb[4096];
 line("class39",GetTokenInformation(tk,39,tb,4096,&r)?0:GetLastError());line("class39len",r);
 file("sys32",L"C:\\Windows\\System32",GENERIC_READ);file("root",L"C:\\",GENERIC_READ);file("condrv",L"\\\\.\\CON",GENERIC_READ);file("nul",L"\\\\.\\NUL",GENERIC_READ|GENERIC_WRITE);
 file("apphelp",L"C:\\Windows\\System32\\apphelp.dll",GENERIC_READ);file("sysmain",L"C:\\Windows\\apppatch\\sysmain.sdb",GENERIC_READ);
 key("k_sm",L"SYSTEM\\CurrentControlSet\\Control\\Session Manager");key("k_certdlls",L"SYSTEM\\CurrentControlSet\\Control\\Session Manager\\AppCertDlls");
 key("k_safer",L"SOFTWARE\\Policies\\Microsoft\\Windows\\Safer\\CodeIdentifiers");key("k_ifeo",L"SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion\\Image File Execution Options");
 key("k_sxs",L"SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\SideBySide");key("k_winsock",L"SYSTEM\\CurrentControlSet\\Services\\WinSock2\\Parameters");key("k_appcompat",L"SYSTEM\\CurrentControlSet\\Control\\Session Manager\\AppCompatCache");
 SECURITY_DESCRIPTOR sd;InitializeSecurityDescriptor(&sd,1);SetSecurityDescriptorDacl(&sd,1,0,0);SECURITY_ATTRIBUTES sa={sizeof sa,&sd,0};
 spawn("rel_0",L"..\\input\\exp.exe",0,0,0,0);spawn("abs_0",self,0,0,0,0);spawn("abs_detached",self,DETACHED_PROCESS,0,0,0);spawn("abs_nowindow",self,CREATE_NO_WINDOW,0,0,0);
 spawn("abs_susp_detached",self,DETACHED_PROCESS|CREATE_PRESERVE_CODE_AUTHZ_LEVEL,0,0,0);spawn("abs_nulldacl",self,DETACHED_PROCESS,0,&sa,0);spawn("abs_desk",self,DETACHED_PROCESS,0,0,L"");
 spawn("abs_unicodeenv",self,DETACHED_PROCESS|CREATE_DEFAULT_ERROR_MODE,L"C:\\Windows\\System32",0,0);
 ntspawn("nt_max",self,MAXIMUM_ALLOWED,MAXIMUM_ALLOWED);ntspawn("nt_all",self,PROCESS_ALL_ACCESS,THREAD_ALL_ACCESS);
 HMODULE w=LoadLibraryW(L"ws2_32.dll");line("ws2load",w?0:GetLastError());if(w){int(WINAPI*st)(WORD,void*)=(void*)GetProcAddress(w,"WSAStartup");static BYTE d[600];line("wsastartup",st(0x202,d));}
 {HMODULE nt=GetModuleHandleW(L"ntdll.dll");(void)nt;file("afd",L"\\\\.\\GLOBALROOT\\Device\\Afd\\Endpoint",GENERIC_READ|GENERIC_WRITE);}
 HANDLE h=CreateFileW(L"exp.txt",GENERIC_WRITE,0,0,CREATE_ALWAYS,128,0);DWORD k;WriteFile(h,buf,L,&k,0);CloseHandle(h);ExitProcess(0);}
