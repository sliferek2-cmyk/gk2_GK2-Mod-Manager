@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0Sprawdz-mody.cmd" --gui %*
exit /b %ERRORLEVEL%
