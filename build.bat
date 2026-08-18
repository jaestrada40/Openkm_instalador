@echo off
setlocal enabledelayedexpansion
title Build OpenKM Desktop Installer

echo ============================================
echo  OpenKM Desktop - Build Installer
echo ============================================
echo.

:: ---- 1. Instalar dependencias ----
echo [1/3] Instalando dependencias Python...
pip install -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Fallo la instalacion de dependencias.
    pause & exit /b 1
)

echo.

:: ---- 2. Compilar .exe con PyInstaller ----
echo [2/3] Compilando ejecutable con PyInstaller...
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

:: ---- 3. Compilar instalador con NSIS ----
echo [3/3] Generando instalador con NSIS...

:: Buscar makensis en rutas comunes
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
