@echo off
REM Setup Windows : installe uv si manquant, prepare l'environnement Python
REM et les dependances, verifie la presence des donnees SST.

setlocal EnableDelayedExpansion
cd /d "%~dp0\.."

echo ===========================================================
echo   Plateforme SST -- Setup
echo ===========================================================
echo.

REM --- 1. uv (installeur Python d'Astral) ----------------------------------
where uv >nul 2>&1
if errorlevel 1 (
    echo [1/3] uv non detecte -- installation...
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    set "PATH=%USERPROFILE%\.local\bin;%PATH%"
    echo       OK uv installe.
) else (
    for /f "delims=" %%v in ('uv --version') do set UV_VER=%%v
    echo [1/3] uv deja installe ^(!UV_VER!^).
)

REM --- 2. Environnement virtuel + dependances ------------------------------
echo.
echo [2/3] Synchronisation de l'environnement Python...
echo       ^(peut prendre 2-5 min au premier lancement, ~10 s ensuite^)
uv sync --quiet
if errorlevel 1 (
    echo ERREUR pendant uv sync. Verifie ta connexion internet.
    pause
    exit /b 1
)

REM --- 3. Verification du dossier de donnees -------------------------------
echo.
set "DATA_NEW=data\SST_1985_2025"
set "DATA_OLD=SST_1985_2025"
set N=0

if exist "%DATA_NEW%" (
    for %%f in ("%DATA_NEW%\SST_*.nc") do set /a N+=1
    if !N! gtr 0 (
        echo [3/3] OK Donnees detectees dans %DATA_NEW%\ ^(!N! fichiers NetCDF^).
        goto :data_ok
    )
)

if exist "%DATA_OLD%" (
    for %%f in ("%DATA_OLD%\SST_*.nc") do set /a N+=1
    if !N! gtr 0 (
        echo [3/3] OK Donnees detectees dans %DATA_OLD%\ ^(legacy^) ^(!N! fichiers^).
        goto :data_ok
    )
)

echo [3/3] ATTENTION : aucune donnee SST detectee.
echo.
echo     Copie tes fichiers NetCDF ^(SST_YYYY_MM.nc^) dans :
echo        %CD%\data\SST_1985_2025\
echo.

:data_ok
echo.
echo ===========================================================
echo   OK Setup termine.
echo   Lance l'app : scripts\start.bat  ^(ou double-clic dessus^)
echo ===========================================================
pause
