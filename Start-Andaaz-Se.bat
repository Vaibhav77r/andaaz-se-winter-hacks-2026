@echo off
setlocal
cd /d "%~dp0"
py -3.12 -V >nul 2>nul
if errorlevel 1 goto python
py -3.12 launch.py %*
goto done
:python
python launch.py %*
:done
if errorlevel 1 (
  echo Check the messages above. Use 64-bit Python 3.12 and extract the entire ZIP first.
  pause
  exit /b 1
)
