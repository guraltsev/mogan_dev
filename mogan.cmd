@echo off
rem Entry point on Windows: forwards all arguments to mogan.py.
python "%~dp0mogan.py" %*
exit /b %errorlevel%
