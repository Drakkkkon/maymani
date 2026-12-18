; Установщик сервера Мое_ютуб (Inno Setup 6). Сборка: ISCC /DAPPVER=0.5.0 /DEXEFILE=путь\к\exe installer.iss
#ifndef APPVER
  #define APPVER "0.0.0"
#endif
#ifndef EXEFILE
  #define EXEFILE "Moe_youtube_server.exe"
#endif

[Setup]
AppId={{B6F1D2E4-7C3A-4E58-9A21-5D0E3F7C1A90}
AppName=Мое_ютуб сервер
AppVersion={#APPVER}
AppVerName=Мое_ютуб сервер {#APPVER}
AppPublisher=Moe
DefaultDirName={localappdata}\Programs\Moe_youtube
DefaultGroupName=Мое_ютуб
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputBaseFilename=Moe_youtube_server_Setup_v{#APPVER}
SetupIconFile=moe_youtube.ico
UninstallDisplayIcon={app}\moe_youtube.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать значок на рабочем столе"
Name: "autostart"; Description: "Запускать сервер при входе в Windows (свёрнутым)"; Flags: unchecked

[Files]
Source: "{#EXEFILE}"; DestDir: "{app}"; DestName: "Moe_youtube_server.exe"; Flags: ignoreversion
Source: "moe_youtube.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autodesktop}\Мое_ютуб сервер"; Filename: "{app}\Moe_youtube_server.exe"; IconFilename: "{app}\moe_youtube.ico"; Tasks: desktopicon
Name: "{autoprograms}\Мое_ютуб\Мое_ютуб сервер"; Filename: "{app}\Moe_youtube_server.exe"; IconFilename: "{app}\moe_youtube.ico"
Name: "{autoprograms}\Мое_ютуб\Удалить Мое_ютуб сервер"; Filename: "{uninstallexe}"
Name: "{userstartup}\Мое_ютуб сервер"; Filename: "{app}\Moe_youtube_server.exe"; IconFilename: "{app}\moe_youtube.ico"; Parameters: "--minimized"; Tasks: autostart

[Run]
Filename: "{app}\Moe_youtube_server.exe"; Description: "Запустить Мое_ютуб сервер"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM Moe_youtube_server.exe"; Flags: runhidden; RunOnceId: "KillServer"

[Code]
// Перед установкой (в том числе поверх старой версии) останавливаем работающий сервер.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  rc: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM Moe_youtube_server.exe', '', SW_HIDE, ewWaitUntilTerminated, rc);
  Result := '';
end;

// Данные (подписки, кэш) лежат в %LOCALAPPDATA%\Moe_youtube и при удалении программы остаются.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usDone then
    if not UninstallSilent then
      MsgBox('Программа удалена. Ваши подписки и скачанные видео остались в папке' + #13#10 +
             ExpandConstant('{localappdata}\Moe_youtube') + #13#10 + 'Её можно удалить вручную.', mbInformation, MB_OK);
end;
