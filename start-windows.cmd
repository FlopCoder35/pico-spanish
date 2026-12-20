@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.13 -m venv .venv
  if errorlevel 1 goto failed
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
"%PY%" manage.py fetch_model || goto failed
"%PY%" manage.py migrate --noinput || goto failed
echo.
echo Pico is ready. Open http://127.0.0.1:8000/ and choose Try the demo.
echo Press Ctrl+C here to stop the server.
"%PY%" manage.py runserver 127.0.0.1:8000 --noreload
if errorlevel 1 goto failed
exit /b 0
:failed
echo Please check the error above. Setup requires Python 3.13 and a network connection.
pause
exit /b 1
