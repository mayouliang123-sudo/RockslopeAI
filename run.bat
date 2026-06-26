@echo off
cd /d "%~dp0"

REM === RockSlopeAI ===
set PY=
if exist "python\python.exe" set "PY=python\python.exe" & goto :run

for %%d in (
    "C:\Python311" "C:\Python312" "C:\Python313" "C:\Python310"
    "C:\Program Files\Python311" "C:\Program Files\Python312"
    "%LOCALAPPDATA%\Programs\Python\Python311"
    "%LOCALAPPDATA%\Programs\Python\Python312"
    "%LOCALAPPDATA%\Programs\Python\Python313"
    "%USERPROFILE%\anaconda3" "%USERPROFILE%\miniconda3"
    "C:\Anaconda3" "C:\Miniconda3"
) do if exist "%%~d\python.exe" set "PY=%%~d\python.exe" & goto :run

where python >nul 2>&1 && for /f "delims=" %%i in ('where python 2^>nul') do set "PY=%%i" & goto :run

echo Python not found. Please install Python 3.11+
pause & exit /b 1

:run
echo RockSlopeAI - Starting...
echo Python: %PY%

"%PY%" -c "import streamlit" >nul 2>&1 || (
    echo Installing dependencies...
    "%PY%" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn 2>nul
    if errorlevel 1 (
        "%PY%" -m pip install -r requirements.txt -i https://mirrors.aliyun.com/pypi/simple --trusted-host mirrors.aliyun.com 2>nul
    )
)

if not exist "%USERPROFILE%\.streamlit" mkdir "%USERPROFILE%\.streamlit" 2>nul
echo [general]> "%USERPROFILE%\.streamlit\credentials.toml"
echo email = "">> "%USERPROFILE%\.streamlit\credentials.toml"
echo [browser]> "%USERPROFILE%\.streamlit\config.toml"
echo gatherUsageStats = false>> "%USERPROFILE%\.streamlit\config.toml"
echo [server]>> "%USERPROFILE%\.streamlit\config.toml"
echo enableXsrfProtection = false>> "%USERPROFILE%\.streamlit\config.toml"
echo enableCORS = false>> "%USERPROFILE%\.streamlit\config.toml"

echo.
echo ========================================
echo   RockSlopeAI
echo   http://localhost:8503
echo   Press Ctrl+C to stop
echo ========================================
echo.
start http://localhost:8503
"%PY%" -m streamlit run app.py --server.port 8503 --browser.gatherUsageStats false --server.enableXsrfProtection false --server.enableCORS false

pause
