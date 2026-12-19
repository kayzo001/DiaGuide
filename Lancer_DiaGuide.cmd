@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0start.ps1"
if errorlevel 1 (
    echo Echec du demarrage. Consultez START.md et les journaux Docker.
    pause
    exit /b 1
)
echo Interface: http://localhost:8501
pause
