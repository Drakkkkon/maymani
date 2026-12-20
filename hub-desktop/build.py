"""Build NSIS per-user Windows x64 setup from staged embedded Windows Python."""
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
files=['apk_panel.py','apk_wifi.py','phone.py','hub.py','manager.py','hub_sdk.py','discovery.py','import_ui.py','catalog.py','assets.py','store.py','notifications.py','programs.json','README.md','SDK.md','CHANGELOG.md','quality_gate.py','requirements.txt','Hub.exe']
text=r'''Unicode True
!include "MUI2.nsh"
!include "LogicLib.nsh"
Name "Hub __V__"
OutFile "delivery/Hub-Setup-__V__.exe"
Icon "icons/Hub.ico"
InstallDir "$LOCALAPPDATA\Programs\Hub"
RequestExecutionLevel user
SetCompressor /FINAL zlib
BrandingText "Hub __V__"
VIProductVersion "__V__.0"
VIAddVersionKey /LANG=1049 "ProductName" "Hub"
VIAddVersionKey /LANG=1049 "FileDescription" "Мастер установки Hub"
VIAddVersionKey /LANG=1049 "FileVersion" "__V__"
VIAddVersionKey /LANG=1049 "LegalCopyright" "Личный проект Drakkkkon"
!define MUI_ICON "icons/Hub.ico"
!define MUI_UNICON "icons/Hub.ico"
!define MUI_WELCOMEPAGE_TEXT "Личный магазин программ и игр. Устанавливается для текущего пользователя Windows x64. Ваши программы и данные останутся нетронутыми."
!define MUI_FINISHPAGE_RUN "$INSTDIR\Hub.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Запустить Hub"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"
Function .onInit
check:
 System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\Drakkkkon.PersonalHub") p .r0'
 StrCmp $0 0 done
 System::Call 'kernel32::CloseHandle(p r0)'
 MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Закройте Hub через меню Выход в системном трее, затем нажмите Повтор." IDRETRY check
 Abort
done:
FunctionEnd
Function un.onInit
check:
 System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\Drakkkkon.PersonalHub") p .r0'
 StrCmp $0 0 done
 System::Call 'kernel32::CloseHandle(p r0)'
 MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Закройте Hub через меню Выход в системном трее, затем нажмите Повтор." IDRETRY check
 Abort
done:
FunctionEnd
Section "Hub — основная программа" Core
SectionIn RO
SetOutPath "$INSTDIR"
'''.replace('__V__',VERSION)
for f in files:text+=f'File "{f}"\n'
for d in ('runtime','suite','icons','previews','site-assets'):
 text+=f'SetOutPath "$INSTDIR\\{d}"\nFile /r /x "__pycache__" "{d}/*"\n'
text+=r'''
SetOutPath "$INSTDIR"
CreateDirectory "$SMPROGRAMS\Hub"
WriteUninstaller "$INSTDIR\Uninstall.exe"
CreateShortcut "$SMPROGRAMS\Hub\Hub.lnk" "$INSTDIR\Hub.exe" "" "$INSTDIR\icons\Hub.ico"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "DisplayName" "Hub"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "DisplayVersion" "__V__"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "DisplayIcon" "$INSTDIR\icons\Hub.ico"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "InstallLocation" "$INSTDIR"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "UninstallString" '"$INSTDIR\Uninstall.exe"'
WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub" "NoModify" 1
SectionEnd
Section "Значок на рабочем столе"
CreateShortcut "$DESKTOP\Hub.lnk" "$INSTDIR\Hub.exe" "" "$INSTDIR\icons\Hub.ico"
SectionEnd
Section /o "Запускать Hub вместе с Windows"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "PersonalHub" '"$INSTDIR\Hub.exe" --background'
SectionEnd
Section "Uninstall"
; Restore only the personal LNK files Hub backed up. Keep the persistent backup
; and all app data even if a conflict or permission issue prevents restoration.
ExecWait '"$INSTDIR\runtime\python.exe" "$INSTDIR\discovery.py" --restore-all' $0
${If} $0 != 0
 MessageBox MB_OK|MB_ICONEXCLAMATION "Некоторые ярлыки не восстановлены. Их копии сохранены в $LOCALAPPDATA\Hub\HiddenDesktop."
${EndIf}
Delete "$DESKTOP\Hub.lnk"
Delete "$SMPROGRAMS\Hub\Hub.lnk"
RMDir "$SMPROGRAMS\Hub"
DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "PersonalHub"
DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PersonalHub"
'''.replace('__V__',VERSION)
for f in files:text+=f'Delete "$INSTDIR\\{f}"\n'
for d in ('runtime','suite','icons','previews','site-assets','__pycache__'):text+=f'RMDir /r "$INSTDIR\\{d}"\n'
text+=r'''Delete "$INSTDIR\Uninstall.exe"
RMDir "$INSTDIR"
SectionEnd
'''
(P/'delivery').mkdir(exist_ok=True)
nsi('setup',text)

