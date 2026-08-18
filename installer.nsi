; Instalador OpenKM Desktop - NSIS Script
; Requiere NSIS instalado: https://nsis.sourceforge.io/

!define APP_NAME "OpenKM Desktop"
!define APP_VERSION "1.0"
!define APP_EXE "OpenKM Desktop.exe"
!define INSTALL_DIR "$PROGRAMFILES64\OpenKM Desktop"
!define PUBLISHER "MINFIN"

Name "${APP_NAME}"
OutFile "OpenKM Desktop Installer.exe"
InstallDir "${INSTALL_DIR}"
InstallDirRegKey HKLM "Software\${APP_NAME}" "InstallDir"
RequestExecutionLevel admin
SetCompressor lzma

; Paginas del instalador
Page directory
Page instfiles

; Paginas del desinstalador
UninstPage uninstConfirm
UninstPage instfiles

Section "Instalar ${APP_NAME}"
  SetOutPath "$INSTDIR"

  ; Copiar el ejecutable
  File "dist\OpenKM Desktop.exe"

  ; Copiar iconos
  File /nonfatal "img\logo.png"
  File "img\icono-desktop.ico"

  ; Crear acceso directo en el escritorio con icono
  CreateShortcut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\icono-desktop.ico"

  ; Crear acceso directo en el menu inicio con icono
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\icono-desktop.ico"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Desinstalar.lnk" "$INSTDIR\uninstall.exe"

  ; Registrar en Agregar o quitar programas
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
    "DisplayName" "${APP_NAME}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
    "UninstallString" "$INSTDIR\uninstall.exe"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
    "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
    "Publisher" "${PUBLISHER}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}" \
    "InstallLocation" "$INSTDIR"

  ; Guardar ruta de instalacion
  WriteRegStr HKLM "Software\${APP_NAME}" "InstallDir" "$INSTDIR"

  ; Crear desinstalador
  WriteUninstaller "$INSTDIR\uninstall.exe"

  MessageBox MB_OK "Instalacion completada.$\n$\nSe creo un acceso directo en el escritorio."
SectionEnd

Section "Uninstall"
  Delete "$INSTDIR\${APP_EXE}"
  Delete "$INSTDIR\logo.png"
  Delete "$INSTDIR\icono-desktop.ico"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"

  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\Desinstalar.lnk"
  RMDir "$SMPROGRAMS\${APP_NAME}"

  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"
  DeleteRegKey HKLM "Software\${APP_NAME}"

  MessageBox MB_OK "${APP_NAME} ha sido desinstalado."
SectionEnd
