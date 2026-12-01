@echo off
rem Launch the offline arcade with no console window (pythonw). Double-clicking start_offline.pyw does the same.
set "PYW=%LOCALAPPDATA%\Programs\Python\Python313\pythonw.exe"
if not exist "%PYW%" set "PYW=pythonw"
start "" "%PYW%" "%~dp0start_offline.pyw"
