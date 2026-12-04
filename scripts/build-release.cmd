@echo off
rem Windowless release build -> src\build\dist-release (the window stays open at the end)
python "%~dp0..\mogan_dev" build release
set "RC=%errorlevel%"
pause
exit /b %RC%
