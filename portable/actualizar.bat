@echo off
setlocal
title Actualizar ClipForge
cd /d "%~dp0"

set ZIP=%~dp0ClipForge-actualizacion.zip
if not exist "%ZIP%" set ZIP=%USERPROFILE%\Downloads\ClipForge-actualizacion.zip
if not exist "%ZIP%" (
    echo No encuentro ClipForge-actualizacion.zip
    echo Descargalo y dejalo en esta carpeta o en Descargas.
    pause
    exit /b 1
)

echo Cierra la ventana de ClipForge antes de seguir.
pause

tar -tf "%ZIP%" | findstr /c:"backend/app/main.py" >nul
if errorlevel 1 (
    echo El archivo no parece una actualizacion de ClipForge. No se cambia nada.
    pause
    exit /b 1
)

if exist "backend\app" rmdir /s /q "backend\app"
if exist "frontend\dist" rmdir /s /q "frontend\dist"
tar -xf "%ZIP%" -C "%~dp0."
if errorlevel 1 (
    echo Fallo al descomprimir. Vuelve a descargar el ZIP y repite.
    pause
    exit /b 1
)
echo.
echo Actualizado. Tus videos, clips y cuentas no se han tocado.
pause
