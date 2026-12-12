@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
echo GK2 Mod Manager 0.1.0 - raport zgodnosci (tylko odczyt)
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,8) else 1)" >nul 2>&1
if not errorlevel 1 goto pylauncher
python -c "import sys; sys.exit(0 if sys.version_info >= (3,8) else 1)" >nul 2>&1
if not errorlevel 1 goto pythonlauncher
echo BLAD: Wymagany jest Python 3.8 lub nowszy.
set "RESULT=1"
goto finish
:pylauncher
py -3 "%~dp0manager.py" %*
set "RESULT=%ERRORLEVEL%"
goto finish
:pythonlauncher
python "%~dp0manager.py" %*
set "RESULT=%ERRORLEVEL%"
:finish
pause
exit /b %RESULT%
