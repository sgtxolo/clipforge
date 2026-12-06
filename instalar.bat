@echo off
setlocal
title ClipForge - instalacion
cd /d "%~dp0"

set HF_HUB_DISABLE_SYMLINKS_WARNING=1
set "PY311=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"

echo ==============================================
echo   ClipForge - instalacion
echo ==============================================
echo.

rem --- 1. Entorno virtual de Python ---
if exist "backend\.venv\Scripts\python.exe" (
    echo [1/4] El entorno de Python ya existe ^(backend\.venv^).
) else (
    if not exist "%PY311%" (
        echo [ERROR] No se encontro Python 3.11 en:
        echo         %PY311%
        echo         Instalalo desde https://www.python.org/downloads/ ^(version 3.11, "solo para mi"^).
        goto :fallo
    )
    echo [1/4] Creando entorno de Python en backend\.venv ...
    "%PY311%" -m venv "backend\.venv"
    if errorlevel 1 goto :fallo
)

rem --- 2. Dependencias de Python ---
echo.
echo [2/4] Instalando dependencias de Python ^(puede tardar varios minutos^)...
"backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :fallo
"backend\.venv\Scripts\python.exe" -m pip install -r "backend\requirements.txt"
"backend\.venv\Scripts\python.exe" -m pip install --no-deps rapidocr-onnxruntime==1.4.4
if errorlevel 1 goto :fallo

rem --- 3. Configuracion ---
echo.
if exist ".env" (
    echo [3/4] Ya existe .env, no se modifica.
) else (
    echo [3/4] Creando .env a partir de .env.example ...
    copy /y ".env.example" ".env" >nul
    if errorlevel 1 goto :fallo
)

rem --- 4. Interfaz web ---
echo.
where npm >nul 2>nul
if errorlevel 1 (
    echo [4/4] [AVISO] npm no esta instalado: no se compila la interfaz web.
    echo         Instala Node.js 20 LTS desde https://nodejs.org/ y vuelve a ejecutar instalar.bat.
) else (
    echo [4/4] Compilando la interfaz web...
    call npm --prefix frontend install
    if errorlevel 1 goto :fallo
    call npm --prefix frontend run build
    if errorlevel 1 goto :fallo
)

echo.
echo ==============================================
echo   Instalacion terminada.
echo   Revisa .env si quieres cambiar la carpeta de datos o el modelo.
echo   Para arrancar ClipForge haz doble clic en iniciar.bat
echo ==============================================
pause
endlocal
exit /b 0

:fallo
echo.
echo [ERROR] La instalacion no se completo. Revisa los mensajes de arriba.
pause
exit /b 1
