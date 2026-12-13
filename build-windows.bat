@echo off
setlocal
rem ---------------------------------------------------------------
rem  Builds ART on Windows. Needs a *dedicated* MSYS2 install in
rem  C:\msys2-art  (see BUILD-WINDOWS-EXE.md). Fast mode: roughly 45-90 min on a typical PC.
rem ---------------------------------------------------------------
set MSYS=C:\msys2-art
if not exist "%MSYS%\msys2_shell.cmd" (
  echo MSYS2 was not found in %MSYS%.
  echo Install it from https://www.msys2.org and choose C:\msys2-art as the
  echo installation folder, then run this file again.
  pause
  exit /b 1
)
cd /d "%~dp0"
rem  "build-windows.bat full" = also build the optional extras (slower)
if /i "%~1"=="full" (set FAST=0) else (set FAST=1)
echo Updating MSYS2 (step 1 of 2)...
call "%MSYS%\msys2_shell.cmd" -ucrt64 -defterm -no-start -here -c "pacman --noconfirm -Syu"
echo Updating MSYS2 (step 2 of 2)...
call "%MSYS%\msys2_shell.cmd" -ucrt64 -defterm -no-start -here -c "pacman --noconfirm -Syu"
echo Building ART...
call "%MSYS%\msys2_shell.cmd" -ucrt64 -defterm -no-start -here -c "bash ./build-windows.sh"
echo.
echo Finished. If it did not say DONE, see art-build-work\build.log
pause
