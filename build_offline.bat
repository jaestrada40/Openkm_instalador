@echo off
setlocal enabledelayedexpansion
title Build OpenKM Desktop Installer (offline)

echo ============================================
echo  OpenKM Desktop - Build Installer (offline)
echo ============================================
echo.
echo NOTA: este script omite "pip install" porque ESET bloquea
echo el acceso SSL a pypi.org. Usa las dependencias ya instaladas
echo en el Python local. Si falta algo, instalalo manualmente o
echo desactiva temporalmente el filtrado SSL de ESET y usa build.bat.
echo.

:: ---- 1. Compilar .exe con PyInstaller ----
echo [1/2] Compilando ejecutable con PyInstaller...
pyinstaller "OpenKM Desktop.spec" --clean
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Fallo la compilacion del ejecutable.
    pause & exit /b 1
)

if not exist "dist\OpenKM Desktop.exe" (
    echo ERROR: No se encontro el ejecutable en dist\
    pause & exit /b 1
)

echo.

:: ---- 2. Compilar instalador con NSIS ----
echo [2/2] Generando instalador con NSIS...

set MAKENSIS=
if exist "C:\Program Files (x86)\NSIS\makensis.exe" set MAKENSIS=C:\Program Files (x86)\NSIS\makensis.exe
if exist "C:\Program Files\NSIS\makensis.exe"       set MAKENSIS=C:\Program Files\NSIS\makensis.exe

if "!MAKENSIS!"=="" (
    echo ERROR: No se encontro NSIS. Descargalo desde https://nsis.sourceforge.io/
    pause & exit /b 1
)

"!MAKENSIS!" installer.nsi
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Fallo la generacion del instalador.
    pause & exit /b 1
)

echo.
echo ============================================
echo  LISTO: OpenKM Desktop Installer.exe
echo ============================================
echo.
pause
