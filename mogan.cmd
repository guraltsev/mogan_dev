@echo off
rem Entry point on Windows: forwards all arguments to mogan_dev.
python "%~dp0mogan_dev" %*
exit /b %errorlevel%
