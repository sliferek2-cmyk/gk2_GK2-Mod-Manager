@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
echo GK2 Mod Manager 0.1.0 - raport zgodnosci (tylko odczyt)
set "INSTALL_ONLY="
if /i "%~1"=="--install-python" set "INSTALL_ONLY=1"
set "INSTALL_TRIED="
rem Do not let a newer Python Install Manager download a runtime without consent.
set "PYTHON_MANAGER_AUTOMATIC_INSTALL=0"
set "LOCALPY=%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
set "PROBE=import sys, argparse, csv, hashlib, json, pathlib, struct; sys.exit(0 if sys.version_info.major == 3 and sys.version_info[:2] >= (3,8) and sys.version_info.releaselevel == 'final' else 1)"
:findpython
if exist "%LOCALPY%" (
    "%LOCALPY%" -I -c "%PROBE%" >nul 2>&1
    if not errorlevel 1 (
        set "PYEXE=%LOCALPY%"
        goto direct
    )
)
rem Search PATH only (not the current working directory).
for /f "delims=" %%I in ('where.exe $PATH:py.exe 2^>nul') do (
    "%%I" -3 -I -c "%PROBE%" >nul 2>&1
    if not errorlevel 1 (
        set "PYLAUNCHER=%%I"
        goto pylauncher
    )
)
for /f "delims=" %%I in ('where.exe $PATH:python.exe 2^>nul') do (
    rem Skip the Microsoft Store placeholder, which can open the Store.
    if /i not "%%I"=="%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" (
        "%%I" -I -c "%PROBE%" >nul 2>&1
        if not errorlevel 1 (
            set "PYEXE=%%I"
            goto direct
        )
    )
)
if defined INSTALL_TRIED goto missing
set "INSTALL_TRIED=1"
if not exist "%~dp0Zainstaluj-Pythona.ps1" goto missing
if not exist "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" goto missing
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Zainstaluj-Pythona.ps1"
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" goto finish
goto findpython
:pylauncher
"%PYLAUNCHER%" -3 --version
if defined INSTALL_ONLY goto ready
"%PYLAUNCHER%" -3 -E -s "%~dp0manager.py" %*
set "RESULT=%ERRORLEVEL%"
goto finish
:direct
"%PYEXE%" --version
if defined INSTALL_ONLY goto ready
"%PYEXE%" -E -s "%~dp0manager.py" %*
set "RESULT=%ERRORLEVEL%"
goto finish
:ready
echo Zgodny Python jest gotowy. Uruchom Sprawdz-mody.cmd, aby wykonac raport.
set "RESULT=0"
goto finish
:missing
echo BLAD: Nie znaleziono sprawnego Pythona 3.8+ ani nie udalo sie go przygotowac.
echo Sprawdz, czy wypakowano caly ZIP, i komunikaty instalatora.
set "RESULT=1"
:finish
pause
exit /b %RESULT%
