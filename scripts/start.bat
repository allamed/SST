@echo off
REM Lance la plateforme SST sur http://localhost:8501 et ouvre le navigateur.

cd /d "%~dp0\.."

if not exist ".venv" (
    echo L'environnement n'est pas installe. Lance d'abord scripts\setup.bat
    pause
    exit /b 1
)

set "PATH=%USERPROFILE%\.local\bin;%PATH%"

REM Ouvre le navigateur apres ~2s
start "" /min cmd /c "timeout /t 2 >nul && start http://localhost:8501"

echo ^> Lancement de la plateforme SST sur http://localhost:8501
echo   (Ctrl+C pour arreter)
echo.
uv run streamlit run platform\app.py --browser.gatherUsageStats false
