@echo off
setlocal EnableExtensions DisableDelayedExpansion
call "%~dp0Sprawdz-mody.cmd" --install-python
exit /b %ERRORLEVEL%
