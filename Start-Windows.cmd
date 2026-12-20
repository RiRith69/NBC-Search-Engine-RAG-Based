@echo off
setlocal
cd /d "%~dp0"
echo NBC Search Engine - local starter
echo Requires Python 3.12 and Node.js 22 or 24. First setup needs internet.
where node >nul 2>&1 || goto :missing
where npm >nul 2>&1 || goto :missing
if not exist "backend\.venv\Scripts\python.exe" (
  where py >nul 2>&1
  if errorlevel 1 (
    python -m venv backend\.venv
  ) else (
    py -3 -m venv backend\.venv
  )
  if errorlevel 1 goto :fail
)
if not exist "backend\.venv\.ready" (
  backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
  if errorlevel 1 goto :fail
  echo installed>backend\.venv\.ready
)
if not exist "frontend\node_modules\.bin\next.cmd" (
  cd frontend
  call npm ci --no-audit --no-fund
  if errorlevel 1 goto :fail
  cd ..
)
set NEXT_TELEMETRY_DISABLED=1
echo Starting two local servers. Keep both windows open while searching.
echo Open http://127.0.0.1:3000 when the frontend is ready.
cd backend
start "NBC API" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
cd ..\frontend
call npm run dev
if errorlevel 1 goto :fail
exit /b 0
:missing
echo Please install Python and Node.js with npm, then open this file again.
pause
exit /b 1
:fail
echo Startup failed. See the error above and the manual steps in README.md.
pause
exit /b 1
