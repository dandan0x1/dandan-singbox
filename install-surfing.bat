@echo off
setlocal
chcp 65001 >nul
set PYTHONDONTWRITEBYTECODE=1
set PYTHONUTF8=1
where py >nul 2>nul
if not errorlevel 1 (
  py -3 "%~dp0scripts\install_surfing.py" %*
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Please install Python 3.9+ from https://www.python.org/downloads/
    pause
    exit /b 1
  )
  python "%~dp0scripts\install_surfing.py" %*
)
set "INSTALL_RESULT=%ERRORLEVEL%"
echo.
pause
exit /b %INSTALL_RESULT%
