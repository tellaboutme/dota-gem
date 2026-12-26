Unicode true
!include MUI2.nsh
!include runtime.nsh
!include code.nsh
Name "Gem"
OutFile "Gem-Setup.exe"
InstallDir "$LOCALAPPDATA\Gem"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails nevershow
!define UN "Software\Microsoft\Windows\CurrentVersion\Uninstall\Gem"
!define MUI_ICON gem.ico
!define MUI_WELCOMEPAGE_TEXT "Панель для Dota 2: статистика игроков, помощник в пиках, билды в магазине и скины, которые видишь только ты.$\r$\n$\r$\nДота найдётся сама. Если открыт Steam, он на минуту закроется, чтобы вписать параметры запуска.$\r$\n$\r$\nЗакрой Доту и нажми «Установить». Нужен интернет."
!define MUI_FINISHPAGE_TEXT "Запускай Доту в Steam как обычно.$\r$\n$\r$\nПанель открывается клавишей Insert или кнопкой Gem в главном меню.$\r$\n$\r$\nКартинки скинов готовятся ещё несколько минут. О новых версиях панель скажет сама: кнопка в настройках."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"

Section
  ; a pack that is there already is the same one, and may be in use
  IfFileExists "$INSTDIR\packs\${RUNTIME}\python.exe" code
  SetOutPath "$INSTDIR\packs\${RUNTIME}"
  File /r "packs\${RUNTIME}\*"
  code:
  SetOutPath "$INSTDIR\packs\${CODE}"
  File /r "packs\${CODE}\*"
  SetOutPath "$INSTDIR"
  File gem.ico
  WriteUninstaller "$INSTDIR\uninstall.exe"
  WriteRegStr HKCU "${UN}" "DisplayName" "Gem for Dota 2"
  WriteRegStr HKCU "${UN}" "DisplayIcon" "$INSTDIR\gem.ico"
  WriteRegStr HKCU "${UN}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${UN}" "InstallLocation" "$INSTDIR"
  ExecWait '"$INSTDIR\packs\${RUNTIME}\python.exe" -X utf8 "$INSTDIR\packs\${CODE}\gem.py" setup' $0
  StrCmp $0 "0" good
  SetErrorLevel 2
  Abort "Не получилось. Подробности: $INSTDIR\logs"
  good:
SectionEnd

Section Uninstall
  ClearErrors
  FileOpen $1 "$INSTDIR\entry" r
  IfErrors gone
  FileRead $1 $2
  FileClose $1
  StrCpy $3 0
  next:
    StrCpy $4 $2 1 $3
    StrCmp $4 "" gone
    StrCmp $4 " " found
    IntOp $3 $3 + 1
    Goto next
  found:
  StrCpy $5 $2 $3
  IntOp $3 $3 + 1
  StrCpy $6 $2 "" $3
  trim:
    StrCpy $4 $6 1 -1
    StrCmp $4 "$\n" 0 +3
    StrCpy $6 $6 -1
    Goto trim
    StrCmp $4 "$\r" 0 +3
    StrCpy $6 $6 -1
    Goto trim
  ExecWait '"$INSTDIR\packs\$5\pythonw.exe" -X utf8 "$INSTDIR\packs\$6\gem.py" uninstall' $0
  StrCmp $0 "0" gone
  SetErrorLevel 2
  Abort "Не удалилось: сначала закрой Доту и Steam."
  gone:
  RMDir /r "$INSTDIR"
  DeleteRegKey HKCU "${UN}"
SectionEnd
