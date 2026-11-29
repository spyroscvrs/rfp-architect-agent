@echo off
setlocal
set SCRIPT_DIR=%~dp0
if not defined PYTHON_BIN (
  set PYTHON_BIN=python
)
set PYTHONNOUSERSITE=1
set PYTHONPATH=%SCRIPT_DIR%.runtime\site;%SCRIPT_DIR%src
"%PYTHON_BIN%" -m rfp_architect %*
if errorlevel 1 if /I "%PYTHON_BIN%"=="python" (
  py -3 -m rfp_architect %*
)
exit /b %ERRORLEVEL%
