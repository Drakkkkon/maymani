; Установщик «Мое_лента»: без прав администратора, данные пользователя при обновлении и удалении остаются.
#ifndef V
  #define V "2.0.1"
#endif
[Setup]
AppId={{6C0E2B51-6E0B-4B7B-9C58-3D1B5E0A7F20}
AppName=Мое_лента
AppVersion={#V}
AppPublisher=Drakkkkon
AppPublisherURL=https://drakkkkon.github.io/maymani/lenta.html
DefaultDirName={localappdata}\Programs\MoeLenta
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=out
OutputBaseFilename=Moe_lenta_Setup_{#V}
SetupIconFile=app.ico
UninstallDisplayIcon={app}\MoeLenta.exe
UninstallDisplayName=Мое_лента
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
VersionInfoVersion={#V}.0
VersionInfoProductName=Мое_лента
[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
[Tasks]
Name: "desktop"; Description: "Ярлык на рабочем столе"
Name: "autostart"; Description: "Запускать вместе с Windows (сразу возле часов)"; Flags: unchecked
[InstallDelete]
Type: files; Name: "{app}\MoeLenta.exe.config"
[Files]
Source: "out\MoeLenta.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "app.config"; DestDir: "{app}"; DestName: "MoeLenta.exe.config"; Flags: ignoreversion
; установщик сохраняет сам себя: из этой копии программа умеет вернуть прежнюю версию
Source: "{srcexe}"; DestDir: "{localappdata}\MoeLenta\setups"; DestName: "Moe_lenta_Setup_{#V}.exe"; Flags: external ignoreversion uninsneveruninstall skipifsourcedoesntexist; Check: NotSelf
[Icons]
Name: "{autoprograms}\Мое_лента"; Filename: "{app}\MoeLenta.exe"
Name: "{autodesktop}\Мое_лента"; Filename: "{app}\MoeLenta.exe"; Tasks: desktop
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "MoeLenta"; ValueData: """{app}\MoeLenta.exe"" --hidden"; Tasks: autostart
[Run]
Filename: "{app}\MoeLenta.exe"; Description: "Открыть «Мое_лента»"; Flags: postinstall nowait skipifsilent
Filename: "{app}\MoeLenta.exe"; Flags: nowait; Check: Relaunch
[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im MoeLenta.exe"; Flags: runhidden; RunOnceId: "stop"
[Code]
function Relaunch: Boolean; var I: Integer; begin Result := False; for I := 1 to ParamCount do if CompareText(ParamStr(I), '/RELAUNCH') = 0 then Result := True; end;
function NotSelf: Boolean; begin Result := CompareText(ExpandConstant('{srcexe}'), ExpandConstant('{localappdata}\MoeLenta\setups\Moe_lenta_Setup_{#V}.exe')) <> 0; end;
function PrepareToInstall(var NeedsRestart: Boolean): String; var R: Integer; begin Sleep(1500); Exec(ExpandConstant('{sys}\taskkill.exe'), '/im MoeLenta.exe', '', SW_HIDE, ewWaitUntilTerminated, R); Sleep(800); Exec(ExpandConstant('{sys}\taskkill.exe'), '/f /im MoeLenta.exe', '', SW_HIDE, ewWaitUntilTerminated, R); Result := ''; end;
procedure CurUninstallStepChanged(S: TUninstallStep);
begin
  if S = usPostUninstall then begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'MoeLenta');
    if not UninstallSilent then
      if MsgBox('Удалить также подписки, статьи, заметки и копии?'#13#10#13#10'«Нет» оставит их на случай новой установки.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(ExpandConstant('{localappdata}\MoeLenta'), True, True, True);
  end;
end;
