@echo off
cd /d "%~dp0"
call Start-Andaaz-Se.bat --models-only
if not errorlevel 1 echo Restart the app to use the models.
pause
