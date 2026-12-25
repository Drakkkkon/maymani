"""Мои сайты 1.0 ставятся поверх Hub: та же папка, те же данные, та же запись Windows.
Build NSIS per-user Windows x64 setup from staged embedded Windows Python."""
import os,re,subprocess,sys
from pathlib import Path
P=Path(__file__).resolve().parent
os.chdir(P)
VERSION=re.search(r'HUB_VERSION="(\d+\.\d+\.\d+)"',(P/'hub.py').read_text()).group(1)
def nsi(name,source):
 f=P/(name+'.nsi');f.write_text(source,encoding='utf-8-sig')
 subprocess.run([os.getenv('MAKENSIS','makensis'),'-V2',str(f)],check=True)
nsi('launcher',r'''Unicode True
!include "FileFunc.nsh"
Name "Hub"
OutFile "Hub.exe"
Icon "icons/Hub.ico"
RequestExecutionLevel user
SilentInstall silent
Section
SetOutPath "$EXEDIR"
${GetParameters} $R0
Exec '"$EXEDIR\runtime\pythonw.exe" "$EXEDIR\hub.py" $R0'
SectionEnd
''')
NEW=['channel.py','installer.py','library.py','links.py','winfo.py','trust.json','current.json']
files=NEW+['apk_panel.py','apk_wifi.py','phone.py','hub.py','manager.py','hub_sdk.py','discovery.py','import_ui.py','catalog.py','assets.py','store.py','notifications.py','programs.json','README.md','SDK.md','CHANGELOG.md','quality_gate.py','requirements.txt','Hub.exe']
text=r'''Unicode True
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!insertmacro GetParameters
!insertmacro GetOptions
Name "Мои сайты __V__"
OutFile "delivery/MoiSayty-Setup-__V__.exe"
Icon "icons/Hub.ico"
InstallDir "$LOCALAPPDATA\Programs\Hub"
RequestExecutionLevel user
SetCompressor /FINAL zlib
BrandingText "Мои сайты __V__"
VIProductVersion "__V__.0"
VIAddVersionKey /LANG=1049 "ProductName" "Мои сайты"
VIAddVersionKey /LANG=1049 "FileDescription" "Мастер установки «Мои сайты»"
VIAddVersionKey /LANG=1049 "FileVersion" "__V__"
VIAddVersionKey /LANG=1049 "LegalCopyright" "Личный проект Drakkkkon"
!define MUI_ICON "icons/Hub.ico"
!define MUI_UNICON "icons/Hub.ico"
!define MUI_WELCOMEPAGE_TEXT "Каталог ваших программ, игр и сайтов. Ставится поверх прежнего Hub: настройки, программы и ярлыки останутся на месте, прежний Hub сохранится в резервной папке."
!define MUI_FINISHPAGE_RUN "$INSTDIR\Hub.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Открыть «Мои сайты»"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"
Var OLD
Var N
!macro WAITCLOSED
 StrCpy $N 0
 check:
 System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\Drakkkkon.PersonalHub") p .r0'
 StrCmp $0 0 done
 System::Call 'kernel32::CloseHandle(p r0)'
 IfSilent 0 ask
 IntOp $N $N + 1
 IntCmp $N 80 0 +3 0
 SetErrorLevel 3
 Abort
 Sleep 500
 Goto check
 ask:
 MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Закройте «Мои сайты» или Hub: значок у часов, «Выход». Затем нажмите «Повтор»." IDRETRY check
 Abort
 done:
!macroend
Function .onInit
 !insertmacro WAITCLOSED
FunctionEnd
Function un.onInit
 !insertmacro WAITCLOSED
FunctionEnd
Section "Мои сайты" Core
SectionIn RO
; Прежний Hub целиком откладывается один раз. Его окно остаётся доступным из настроек.
StrCpy $OLD ""
${If} ${FileExists} "$INSTDIR\hub.py"
${AndIfNot} ${FileExists} "$INSTDIR\channel.py"
 ReadRegStr $OLD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "DisplayVersion"
 CreateDirectory "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0"
 ClearErrors
 CopyFiles /SILENT "$INSTDIR\*.py" "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0"
 CopyFiles /SILENT "$INSTDIR\*.json" "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0"
 CopyFiles /SILENT "$INSTDIR\*.md" "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0"
 CopyFiles /SILENT "$INSTDIR\Uninstall.exe" "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0"
 CopyFiles /SILENT "$INSTDIR\Hub.exe" "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0"
 ${If} ${FileExists} "$LOCALAPPDATA\Hub\hub.json"
  CopyFiles /SILENT "$LOCALAPPDATA\Hub\hub.json" "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0\state.bak"
 ${EndIf}
 ${IfNot} ${FileExists} "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0\hub.py"
  MessageBox MB_OK|MB_ICONSTOP "Не удалось сохранить прежний Hub. Установка остановлена, ничего не изменилось." /SD IDOK
  SetErrorLevel 4
  Abort
 ${EndIf}
 FileOpen $0 "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0\version.txt" w
 FileWrite $0 "$OLD"
 FileClose $0
${EndIf}
SetOutPath "$INSTDIR"
'''.replace('__V__',VERSION)
for f in files:text+=f'File "{f}"\n'
text+=r'''; Hub 0.7 и новее умеет больше выпуска 0.6.5: остаётся окно, которое стояло у владельца.
${If} ${FileExists} "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0\mycloud.py"
 CopyFiles /SILENT "$LOCALAPPDATA\Hub\UpdateBackups\before-1.0.0\hub.py" "$INSTDIR\hub_classic.py"
${Else}
 File "hub_classic.py"
${EndIf}
'''
for d in ('runtime','suite','icons','previews','site-assets'):
 text+=f'SetOutPath "$INSTDIR\\{d}"\nFile /r /x "__pycache__" "{d}/*"\n'
text+=r'''
SetOutPath "$INSTDIR"
WriteUninstaller "$INSTDIR\Uninstall.exe"
Delete "$SMPROGRAMS\Hub\Hub.lnk"
RMDir "$SMPROGRAMS\Hub"
CreateShortcut "$SMPROGRAMS\Мои сайты.lnk" "$INSTDIR\Hub.exe" "" "$INSTDIR\icons\Hub.ico"
; Ярлык на столе остаётся один: прежний «Hub» получает новое имя. Если его убрали, он не возвращается.
${If} ${FileExists} "$DESKTOP\Hub.lnk"
 Delete "$DESKTOP\Hub.lnk"
 CreateShortcut "$DESKTOP\Мои сайты.lnk" "$INSTDIR\Hub.exe" "" "$INSTDIR\icons\Hub.ico"
${EndIf}
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "DisplayName" "Мои сайты"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "DisplayVersion" "__V__"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "DisplayIcon" "$INSTDIR\icons\Hub.ico"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "InstallLocation" "$INSTDIR"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "UninstallString" '"$INSTDIR\Uninstall.exe"'
WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "NoModify" 1
SectionEnd
Section "Значок на рабочем столе"
${If} $OLD == ""
${AndIfNot} ${FileExists} "$INSTDIR\.installed"
 CreateShortcut "$DESKTOP\Мои сайты.lnk" "$INSTDIR\Hub.exe" "" "$INSTDIR\icons\Hub.ico"
${EndIf}
FileOpen $0 "$INSTDIR\.installed" w
FileWrite $0 "1"
FileClose $0
SectionEnd
Section /o "Запускать «Мои сайты» вместе с Windows"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "PersonalHub" '"$INSTDIR\Hub.exe" --background'
SectionEnd
Function .onInstSuccess
 ${GetParameters} $R0
 ${GetOptions} $R0 "/RELAUNCH" $R1
 IfErrors +2
  Exec '"$INSTDIR\Hub.exe"'
FunctionEnd
Section "Uninstall"
; Restore only the personal LNK files Hub backed up. Keep the persistent backup
; and all app data even if a conflict or permission issue prevents restoration.
ExecWait '"$INSTDIR\runtime\python.exe" "$INSTDIR\discovery.py" --restore-all' $0
${If} $0 != 0
 MessageBox MB_OK|MB_ICONEXCLAMATION "Некоторые ярлыки не восстановлены. Их копии сохранены в $LOCALAPPDATA\Hub\HiddenDesktop."
${EndIf}
Delete "$DESKTOP\Мои сайты.lnk"
Delete "$SMPROGRAMS\Мои сайты.lnk"
Delete "$INSTDIR\.installed"
Delete "$INSTDIR\hub_classic.py"
DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "PersonalHub"
DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub"
'''.replace('__V__',VERSION)
for f in files:text+=f'Delete "$INSTDIR\\{f}"\n'
for f in ('mycloud.py','cloudcore.py','migration.py','private_channel.py','classic.py','studio.py'):text+=f'Delete "$INSTDIR\\{f}"\n'
for d in ('runtime','suite','icons','previews','site-assets','__pycache__'):text+=f'RMDir /r "$INSTDIR\\{d}"\n'
text+=r'''Delete "$INSTDIR\Uninstall.exe"
RMDir "$INSTDIR"
SectionEnd
'''
(P/'delivery').mkdir(exist_ok=True)
nsi('setup',text)

