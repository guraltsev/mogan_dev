@echo off
rem Release with debug info (opens a console window with logs) -> src\build\dist-releasedbg
python "%~dp0..\mogan.py" build releasedbg
set "RC=%errorlevel%"
pause
exit /b %RC%
