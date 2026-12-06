@echo off
setlocal
title ClipForge
cd /d "%~dp0"

set PYTHONUTF8=1
set PYTHONNOUSERSITE=1
set HF_HOME=%~dp0models
set HF_HUB_DISABLE_SYMLINKS_WARNING=1
set PATH=%~dp0ffmpeg;%~dp0python;%PATH%

if not exist ".env" copy /y "env-inicial.txt" ".env" >nul

echo ==============================================
echo   ClipForge - iniciando
echo   Deja esta ventana abierta mientras lo usas.
echo ==============================================
start "" /b cmd /c "ping -n 8 127.0.0.1 >nul & start http://127.0.0.1:8000"
"python\python.exe" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
echo.
echo ClipForge se ha detenido. Si ves un error arriba, haz una foto y enviala.
pause
