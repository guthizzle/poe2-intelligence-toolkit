@echo off
rem Double-click to open the test pool. The first start builds the small app
rem with the C# compiler that is part of Windows; nothing is installed.
setlocal
cd /d "%~dp0"
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
set "NEWEST="
if exist TestPool.exe for /f "delims=" %%i in ('dir /b /o:d TestPool.cs TestPool.exe') do set "NEWEST=%%i"
if /i "%NEWEST%"=="TestPool.exe" goto run
"%CSC%" /nologo /target:winexe /optimize+ /r:System.Windows.Forms.dll /r:System.Drawing.dll /out:TestPool.exe TestPool.cs
if errorlevel 1 (
  echo.
  echo Could not build the app. If it is already open, close it and try again.
  pause
  exit /b 1
)
:run
start "" "%~dp0TestPool.exe" %*
