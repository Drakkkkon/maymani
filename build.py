import os,subprocess,pathlib,shutil
P=pathlib.Path
names='iArchive iDevices iMaterial iDirector iCouncil iTester iEpoch'.split()
def compile_it(src):
 P('temp.nsi').write_text(src,encoding='utf-8-sig')
 subprocess.run([os.getenv('MAKENSIS','makensis'),'-V2','temp.nsi'],check=True)
for n in names:
 compile_it(fr'''Unicode True
RequestExecutionLevel user
SilentInstall silent
Icon "src/{n}.ico"
OutFile "{n}.exe"
Section
SetOutPath "$EXEDIR\..\.."
Exec '"$OUTDIR\runtime\pythonw.exe" "$OUTDIR\start.py" {n}'
SectionEnd''')
s=r'''Unicode True
!include "MUI2.nsh"
Name "Fluent Desktop 0.12.0 — Master Installer"
OutFile "FluentDesktop-0.12.0.exe"
Icon "src/iMaterial.ico"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\FluentDesktop"
SetCompressor /FINAL zlib
!define MUI_WELCOMEPAGE_TEXT "Семь приложений (альфа) для Windows 11 x64. Выберите программы на следующем шаге. Перед обновлением закройте все окна пакета."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"
Section "Общие компоненты" Core
SectionIn RO
SetOutPath "$INSTDIR\runtime"
File /r "runtime/*"
SetOutPath "$INSTDIR"
File "src/*.py"
File "src/*.ico"
File "src/*.json"
File "src/*.jpg"
File "src/*.png"
File "src/*LICENSE"
CreateDirectory "$SMPROGRAMS\Fluent Desktop"
WriteUninstaller "$INSTDIR\Uninstall.exe"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\FluentDesktop" "DisplayName" "Fluent Desktop (Preview)"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\FluentDesktop" "DisplayVersion" "0.12.0"
WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\FluentDesktop" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
'''
for n in names:
 s+=fr'''Section "{n}" Sec{n}
SetOutPath "$INSTDIR\Apps\{n}"
File "{n}.exe"
CreateShortcut "$DESKTOP\{n}.lnk" "$INSTDIR\Apps\{n}\{n}.exe" "" "$INSTDIR\{n}.ico"
CreateShortcut "$SMPROGRAMS\Fluent Desktop\{n}.lnk" "$INSTDIR\Apps\{n}\{n}.exe" "" "$INSTDIR\{n}.ico"
SectionEnd
'''
s+='Section "Uninstall"\n'
for n in names:
 s+=fr'''Delete "$DESKTOP\{n}.lnk"
Delete "$SMPROGRAMS\Fluent Desktop\{n}.lnk"
Delete "$INSTDIR\Apps\{n}\{n}.exe"
RMDir "$INSTDIR\Apps\{n}"
'''
for f in P('src').iterdir():
 if f.is_file():s+='Delete "$INSTDIR\\'+f.name+'"\n'
s+=r'''RMDir "$SMPROGRAMS\Fluent Desktop"
RMDir "$INSTDIR\Apps"
RMDir /r "$INSTDIR\runtime"
RMDir /r "$INSTDIR\__pycache__"
Delete "$INSTDIR\Uninstall.exe"
RMDir "$INSTDIR"
DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\FluentDesktop"
SectionEnd
'''
compile_it(s)
