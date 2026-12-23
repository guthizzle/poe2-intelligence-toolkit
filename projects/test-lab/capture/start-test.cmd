@echo off
rem Double-click to start a capture. Optional arguments go to capture.ps1, e.g.
rem   start-test.cmd -Name lich-01-C1 -Fps 20
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0capture.ps1" %*
