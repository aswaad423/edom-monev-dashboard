@echo off
REM Jalankan FastAPI (:8000) + React Vite (:5173) untuk pengembangan lokal (Windows).
REM Butuh: Python (py) dan Node.js/npm terpasang.
setlocal
cd /d %~dp0

if not exist backend\.venv\Scripts\python.exe (
  echo Membuat venv backend...
  py -3 -m venv backend\.venv
  backend\.venv\Scripts\python.exe -m pip install -q --upgrade pip
  backend\.venv\Scripts\python.exe -m pip install -q -r backend\requirements.txt
)
if not exist frontend\node_modules (
  echo Menginstall dependensi frontend...
  pushd frontend && call npm install && popd
)

echo Backend : http://localhost:8000/docs
echo Frontend: http://localhost:5173
start "EDOM Backend" cmd /k "cd /d %~dp0backend && .venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
start "EDOM Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"
endlocal
