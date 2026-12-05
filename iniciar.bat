@echo off
setlocal
title ClipForge
cd /d "%~dp0"

set HF_HUB_DISABLE_SYMLINKS_WARNING=1
set PYTHONUTF8=1

echo ==============================================
echo   ClipForge - iniciando servidor local
echo ==============================================
echo.

if not exist "backend\.venv\Scripts\python.exe" (
    echo [ERROR] No se encontro el entorno de Python en backend\.venv
    echo         Ejecuta primero instalar.bat
    echo.
    pause
    exit /b 1
)

if not exist ".env" (
    if exist ".env.example" (
        echo No existe .env: copiando .env.example a .env ...
        copy /y ".env.example" ".env" >nul
    )
)

if not exist "frontend\dist\index.html" (
    where npm >nul 2>nul
    if errorlevel 1 (
        echo [AVISO] No se encontro la interfaz compilada ^(frontend\dist^) y npm no esta instalado.
        echo         Instala Node.js o ejecuta instalar.bat. El servidor arrancara igualmente.
        echo.
    ) else (
        echo Compilando la interfaz web por primera vez...
        call npm --prefix frontend install
        if errorlevel 1 goto :error_npm
        call npm --prefix frontend run build
        if errorlevel 1 goto :error_npm
        echo Interfaz compilada.
        echo.
    )
)

echo Abriendo el navegador en http://127.0.0.1:8000 en unos segundos...
start "" /b cmd /c "ping -n 5 127.0.0.1 >nul & start http://127.0.0.1:8000"

echo Servidor en marcha. Cierra esta ventana o pulsa Ctrl+C para detenerlo.
echo.
"backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
if errorlevel 1 (
    echo.
    echo [ERROR] El servidor se detuvo con un error. Revisa los mensajes de arriba.
    echo         Si el puerto 8000 esta ocupado, cierra otras ventanas de ClipForge.
    pause
    exit /b 1
)
endlocal
exit /b 0

:error_npm
echo.
echo [ERROR] Fallo la compilacion de la interfaz web ^(npm^).
pause
exit /b 1
