@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if exist ".venv\ready" goto start
py -3.12 -c "import tkinter" >nul 2>nul && goto make
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" goto direct
echo Python 3.12 wird fuer das Studio gebraucht.
choice /M "Python 3.12 ueber winget installieren" /C JN
if errorlevel 2 exit /b
winget install -e --id Python.Python.3.12 --scope user || goto error
:direct
"%LocalAppData%\Programs\Python\Python312\python.exe" -m venv .venv || goto error
goto deps
:make
py -3.12 -m venv .venv || goto error
:deps
".venv\Scripts\python.exe" -m pip install --only-binary=:all: -r requirements.txt || goto error
echo OK>.venv\ready
:start
".venv\Scripts\python.exe" studio.py || goto error
exit /b
:error
echo Bitte Fehler oben pruefen. Siehe EINRICHTEN.md im Studio-Ordner.
pause
