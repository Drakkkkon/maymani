; Установщик «Мое_Сайты»: без прав администратора, значок на рабочем столе, меню «Пуск», автозапуск.
Unicode true
!include "MUI2.nsh"
!include "nsDialogs.nsh"
!include "LogicLib.nsh"
!include "FileFunc.nsh"
!insertmacro GetFileName
!insertmacro un.GetFileName

!define APP "Мое_Сайты"
!define EXE "Moe_Sayty.exe"
!define UNKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Moe_Sayty"
!define RUNKEY "Software\Microsoft\Windows\CurrentVersion\Run"

Name "${APP}"
Caption "Установка ${APP}"
OutFile "${OUT}"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\Moe_Sayty"
SetCompressor /SOLID lzma
ManifestDPIAware true
BrandingText "${APP} ${VERSION}"
AutoCloseWindow true
VIProductVersion "${VERSION}.0"
VIAddVersionKey /LANG=1049 "ProductName" "${APP}"
VIAddVersionKey /LANG=1049 "FileDescription" "Установка ${APP}"
VIAddVersionKey /LANG=1049 "FileVersion" "${VERSION}"
VIAddVersionKey /LANG=1049 "ProductVersion" "${VERSION}"
VIAddVersionKey /LANG=1049 "LegalCopyright" "Drakkkkon"

!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
!define MUI_BGCOLOR "FFFFFF"

Var CbDesk
Var CbMenu
Var CbAuto
Var CbRun
Var Desk
Var Menu
Var Auto
Var Run
Var Update
Var IconHandle
Var TitleFont

Page custom WelcomeShow
!define MUI_PAGE_HEADER_TEXT "Папка установки"
!define MUI_PAGE_HEADER_SUBTEXT "Программа ставится только для вас, права администратора не нужны"
!define MUI_DIRECTORYPAGE_TEXT_TOP "Мое_Сайты будет установлено в эту папку. Чтобы выбрать другую, нажмите «Обзор». Программа всегда ставится в подпапку Moe_Sayty."
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE DirLeave
!insertmacro MUI_PAGE_DIRECTORY
Page custom OptionsShow OptionsLeave
!define MUI_PAGE_HEADER_TEXT "Устанавливаю…"
!define MUI_PAGE_HEADER_SUBTEXT "Копирую файлы"
!insertmacro MUI_PAGE_INSTFILES
Page custom FinishShow FinishLeave
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"

Function .onInit
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\Moe_Sayty"
  ; обновление ставится туда же, где программа уже стоит
  ReadRegStr $0 HKCU "${UNKEY}" "InstallLocation"
  ${If} $0 != ""
  ${AndIf} ${FileExists} "$0\${EXE}"
    StrCpy $INSTDIR "$0"
  ${EndIf}
  StrCpy $Desk 1
  StrCpy $Menu 1
  StrCpy $Auto 0
  StrCpy $Run 1
  StrCpy $Update 0
  ${If} ${FileExists} "$INSTDIR\${EXE}"
    StrCpy $Update 1
    ${IfNot} ${FileExists} "$DESKTOP\${APP}.lnk"
      StrCpy $Desk 0
    ${EndIf}
    ${IfNot} ${FileExists} "$SMPROGRAMS\${APP}.lnk"
      StrCpy $Menu 0
    ${EndIf}
    ReadRegStr $0 HKCU "${RUNKEY}" "Moe_Sayty"
    ${If} $0 != ""
      StrCpy $Auto 1
    ${EndIf}
  ${EndIf}
FunctionEnd

; папка всегда оканчивается на Moe_Sayty: так удаление программы не заденет чужие файлы
Function DirLeave
  ${GetFileName} "$INSTDIR" $0
  ${If} $0 != "Moe_Sayty"
    StrCpy $INSTDIR "$INSTDIR\Moe_Sayty"
  ${EndIf}
FunctionEnd

Function WelcomeShow
  !insertmacro MUI_HEADER_TEXT "${APP}" "Версия ${VERSION}"
  InitPluginsDir
  File "/oname=$PLUGINSDIR\app.ico" "${ICON}"
  nsDialogs::Create 1018
  Pop $0
  SetCtlColors $0 "" "FFFFFF"
  StrCpy $R0 "Установка ${APP}"
  StrCpy $R1 "Мои игры и программы: версии, APK и сборки для Windows."
  Call BigTitle
  ${NSD_CreateLabel} 24u 92u 270u 24u "Нажмите «Далее», чтобы выбрать папку и параметры."
  Pop $0
  SetCtlColors $0 "5D5A66" "FFFFFF"
  nsDialogs::Show
FunctionEnd

Function BigTitle
  CreateFont $TitleFont "Segoe UI" 16 600
  ${NSD_CreateLabel} 0 52u 100% 18u "$R0"
  Pop $0
  ${NSD_AddStyle} $0 ${SS_CENTER}
  SendMessage $0 ${WM_SETFONT} $TitleFont 1
  SetCtlColors $0 "1B1A1F" "FFFFFF"
  ${NSD_CreateLabel} 0 72u 100% 11u "$R1"
  Pop $0
  ${NSD_AddStyle} $0 ${SS_CENTER}
  SetCtlColors $0 "5D5A66" "FFFFFF"
  ${NSD_CreateIcon} 134u 6u 32u 32u ""
  Pop $0
  System::Call 'user32::LoadImage(p 0, t "$PLUGINSDIR\app.ico", i 1, i 64, i 64, i 0x10) p .s'
  Pop $IconHandle
  SendMessage $0 0x0170 $IconHandle 0
FunctionEnd

!macro Check VAR Y TEXT VALUE
  ${NSD_CreateCheckbox} 24u ${Y} 260u 12u "${TEXT}"
  Pop ${VAR}
  SetCtlColors ${VAR} "1B1A1F" "FFFFFF"
  ${If} ${VALUE} == 1
    ${NSD_Check} ${VAR}
  ${EndIf}
!macroend

Function OptionsShow
  !insertmacro MUI_HEADER_TEXT "${APP}" "Версия ${VERSION}"
  InitPluginsDir
  File "/oname=$PLUGINSDIR\app.ico" "${ICON}"
  nsDialogs::Create 1018
  Pop $0
  SetCtlColors $0 "" "FFFFFF"
  StrCpy $R0 "${APP}"
  StrCpy $R1 "Все мои сайты и версии программ в одном окне."
  Call BigTitle
  !insertmacro Check $CbDesk 88u "Значок на рабочем столе" $Desk
  !insertmacro Check $CbMenu 101u "Значок в меню «Пуск» (нужен для уведомлений)" $Menu
  !insertmacro Check $CbAuto 114u "Запускать вместе с Windows" $Auto
  ${NSD_CreateLabel} 24u 129u 270u 10u "Права администратора не нужны."
  Pop $0
  SetCtlColors $0 "5D5A66" "FFFFFF"
  GetDlgItem $0 $HWNDPARENT 1
  SendMessage $0 ${WM_SETTEXT} 0 "STR:Установить"
  nsDialogs::Show
FunctionEnd

Function OptionsLeave
  ${NSD_GetState} $CbDesk $Desk
  ${NSD_GetState} $CbMenu $Menu
  ${NSD_GetState} $CbAuto $Auto
FunctionEnd

Section
  ; закрываем запущенную программу, иначе файлы не заменить
  nsExec::Exec 'taskkill /F /IM ${EXE}'
  Pop $0
  Sleep 800
  RMDir /r "$INSTDIR\resources"
  SetOutPath "$INSTDIR"
  ClearErrors
  File /r "${SRC}\*.*"
  ${If} ${Errors}
    SetErrorLevel 2
    Abort "Не получилось записать файлы. Закройте «${APP}» и запустите установку ещё раз."
  ${EndIf}
  WriteUninstaller "$INSTDIR\Uninstall.exe"

  ${If} $Desk == 1
    CreateShortcut "$DESKTOP\${APP}.lnk" "$INSTDIR\${EXE}"
  ${ElseIfNot} ${Silent}
    Delete "$DESKTOP\${APP}.lnk"
  ${EndIf}
  ${If} $Menu == 1
    CreateShortcut "$SMPROGRAMS\${APP}.lnk" "$INSTDIR\${EXE}"
  ${ElseIfNot} ${Silent}
    Delete "$SMPROGRAMS\${APP}.lnk"
  ${EndIf}
  ${If} $Auto == 1
    WriteRegStr HKCU "${RUNKEY}" "Moe_Sayty" '"$INSTDIR\${EXE}" --hidden'
  ${ElseIfNot} ${Silent}
    DeleteRegValue HKCU "${RUNKEY}" "Moe_Sayty"
  ${EndIf}

  WriteRegStr HKCU "${UNKEY}" "DisplayName" "${APP}"
  WriteRegStr HKCU "${UNKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNKEY}" "Publisher" "Drakkkkon"
  WriteRegStr HKCU "${UNKEY}" "DisplayIcon" "$INSTDIR\${EXE}"
  WriteRegStr HKCU "${UNKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${UNKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNKEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKCU "${UNKEY}" "EstimatedSize" $0
SectionEnd

Function FinishShow
  !insertmacro MUI_HEADER_TEXT "${APP}" "Версия ${VERSION}"
  nsDialogs::Create 1018
  Pop $0
  SetCtlColors $0 "" "FFFFFF"
  StrCpy $R0 "Готово"
  StrCpy $R1 "Программа установлена."
  Call BigTitle
  !insertmacro Check $CbRun 96u "Запустить ${APP}" $Run
  GetDlgItem $0 $HWNDPARENT 1
  SendMessage $0 ${WM_SETTEXT} 0 "STR:Закрыть"
  GetDlgItem $0 $HWNDPARENT 2
  ShowWindow $0 0
  nsDialogs::Show
FunctionEnd

Function FinishLeave
  ${NSD_GetState} $CbRun $Run
  ${If} $Run == 1
    Exec '"$INSTDIR\${EXE}"'
  ${EndIf}
FunctionEnd

; тихое обновление из самой программы: /S /RUN или /S /RUNHIDDEN
Function .onInstSuccess
  ${If} ${Silent}
    ${GetParameters} $0
    ClearErrors
    ${GetOptions} $0 "/RUNHIDDEN" $1
    ${IfNot} ${Errors}
      Exec '"$INSTDIR\${EXE}" --hidden'
      Return
    ${EndIf}
    ClearErrors
    ${GetOptions} $0 "/RUN" $1
    ${IfNot} ${Errors}
      Exec '"$INSTDIR\${EXE}"'
    ${EndIf}
  ${EndIf}
FunctionEnd

Section "Uninstall"
  nsExec::Exec 'taskkill /F /IM ${EXE}'
  Pop $0
  Sleep 800
  Delete "$DESKTOP\${APP}.lnk"
  Delete "$SMPROGRAMS\${APP}.lnk"
  DeleteRegValue HKCU "${RUNKEY}" "Moe_Sayty"
  DeleteRegKey HKCU "${UNKEY}"
  ; удаляем только свою папку
  ${un.GetFileName} "$INSTDIR" $0
  ${If} $0 == "Moe_Sayty"
    RMDir /r "$INSTDIR"
  ${EndIf}
SectionEnd
