@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Falta el entorno de RevisaIA. Ejecute primero en PowerShell:
    echo   powershell -ExecutionPolicy Bypass -File scripts\Instalar.ps1
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m streamlit run app\dashboard.py --server.address 127.0.0.1 --browser.gatherUsageStats false
if errorlevel 1 pause
