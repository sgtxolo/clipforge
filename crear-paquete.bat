@echo off
cd /d "%~dp0"
if /i "%~1"=="completo" (
    powershell -NoProfile -ExecutionPolicy Bypass -File "portable\crear-paquete.ps1" -Completo
) else (
    powershell -NoProfile -ExecutionPolicy Bypass -File "portable\crear-paquete.ps1"
)
pause
