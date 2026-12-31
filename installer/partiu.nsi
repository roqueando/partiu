; Instalador do Partiu (Windows), por usuário, sem UAC.
;
; Gerado a partir da pasta standalone do Nuitka:
;   makensis /DVERSION=0.1.0 /DSOURCE_DIR=C:\...\dist\Partiu ^
;            /DICON_FILE=C:\...\partiu.ico /DOUTFILE=C:\...\Partiu-Setup.exe installer\partiu.nsi
;
; A página "Edição" grava "standard" (padrão) ou "professional" em edition.txt
; ao lado do executável; o app lê esse arquivo na inicialização.

Unicode true
SetCompressor /SOLID lzma

!ifndef VERSION
  !error "Defina VERSION (ex.: /DVERSION=0.1.0)"
!endif
!ifndef SOURCE_DIR
  !error "Defina SOURCE_DIR com a pasta standalone gerada pelo Nuitka"
!endif
!ifndef ICON_FILE
  !error "Defina ICON_FILE com o caminho do partiu.ico"
!endif
!ifndef OUTFILE
  !define OUTFILE "Partiu-Setup.exe"
!endif

!define APP_NAME "Partiu"
!define APP_EXE "Partiu.exe"
!define COMPANY "fabryk industries"
!define APP_KEY "Software\${APP_NAME}"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"

!include "MUI2.nsh"
!include "nsDialogs.nsh"
!include "LogicLib.nsh"

Name "${APP_NAME}"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\${APP_NAME}"
RequestExecutionLevel user
SetShellVarContext current
BrandingText "${COMPANY}"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${APP_NAME}"
VIAddVersionKey "CompanyName" "${COMPANY}"
VIAddVersionKey "FileDescription" "Offline component tracker"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "2026 ${COMPANY}"

!define MUI_ICON "${ICON_FILE}"
!define MUI_UNICON "${ICON_FILE}"
!define MUI_ABORTWARNING

Var Edition
Var ShortcutName
Var EditionStandardRadio
Var EditionProfessionalRadio

!insertmacro MUI_PAGE_WELCOME
Page custom EditionPage EditionPageLeave
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "PortugueseBR"

Function .onInit
  StrCpy $Edition "standard"
  IfFileExists "$LOCALAPPDATA\Programs\${APP_NAME}\edition.txt" 0 +4
    FileOpen $0 "$LOCALAPPDATA\Programs\${APP_NAME}\edition.txt" r
    FileRead $0 $Edition
    FileClose $0
FunctionEnd

Function EditionPage
  !insertmacro MUI_HEADER_TEXT "Edição" "Escolha qual edição do ${APP_NAME} instalar."

  nsDialogs::Create 1018
  Pop $0
  ${If} $0 == error
    Abort
  ${EndIf}

  ${NSD_CreateRadioButton} 0 0 100% 12u "Padrão (recomendada)"
  Pop $EditionStandardRadio
  ${NSD_CreateLabel} 12u 14u 95% 20u "Versão atual do ${APP_NAME}, para cadastro de componentes, estoque e reparos."
  Pop $0

  ${NSD_CreateRadioButton} 0 52u 100% 12u "${APP_NAME} Professional"
  Pop $EditionProfessionalRadio
  ${NSD_CreateLabel} 12u 66u 95% 30u "Versão profissional, com painel de indicadores e navegação entre workspaces (em desenvolvimento)."
  Pop $0

  ${If} $Edition == "professional"
    ${NSD_Check} $EditionProfessionalRadio
  ${Else}
    ${NSD_Check} $EditionStandardRadio
  ${EndIf}

  nsDialogs::Show
FunctionEnd

Function EditionPageLeave
  ${NSD_GetState} $EditionProfessionalRadio $0
  ${If} $0 == ${BST_CHECKED}
    StrCpy $Edition "professional"
  ${Else}
    StrCpy $Edition "standard"
  ${EndIf}
FunctionEnd

Section "Install"
  SetOutPath "$INSTDIR"
  File /r "${SOURCE_DIR}\*.*"

  FileOpen $0 "$INSTDIR\edition.txt" w
  FileWrite $0 "$Edition"
  FileClose $0

  ${If} $Edition == "professional"
    StrCpy $ShortcutName "${APP_NAME} Professional"
  ${Else}
    StrCpy $ShortcutName "${APP_NAME}"
  ${EndIf}

  Delete "$SMPROGRAMS\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME} Professional.lnk"
  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$DESKTOP\${APP_NAME} Professional.lnk"
  CreateShortcut "$SMPROGRAMS\$ShortcutName.lnk" "$INSTDIR\${APP_EXE}"
  CreateShortcut "$DESKTOP\$ShortcutName.lnk" "$INSTDIR\${APP_EXE}"

  WriteUninstaller "$INSTDIR\uninstall.exe"

  WriteRegStr HKCU "${APP_KEY}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "$ShortcutName"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "${COMPANY}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\${APP_EXE}"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" "$\"$INSTDIR\uninstall.exe$\""
SectionEnd

Section "Uninstall"
  Delete "$SMPROGRAMS\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME} Professional.lnk"
  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$DESKTOP\${APP_NAME} Professional.lnk"

  DeleteRegKey HKCU "${UNINST_KEY}"
  DeleteRegKey HKCU "${APP_KEY}"

  RMDir /r "$INSTDIR"
  ; Os dados do usuário (%APPDATA%\partiu) são mantidos de propósito.
SectionEnd
