@echo off
setlocal
set SCRIPT_DIR=%~dp0
set PYTHONPATH=%SCRIPT_DIR%src
"%SCRIPT_DIR%.venv\Scripts\python.exe" -m rfp_architect %*
exit /b %ERRORLEVEL%
