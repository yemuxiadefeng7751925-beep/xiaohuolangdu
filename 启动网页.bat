@echo off
chcp 936 >nul
cd /d "%~dp0"
set "TMP=%~dp0.cache\tmp"
set "TEMP=%~dp0.cache\tmp"
set "PIP_CACHE_DIR=%~dp0.cache\pip"
if not exist ".cache\tmp" mkdir ".cache\tmp"
if not exist ".venv\Scripts\pythonw.exe" (
  echo 找不到 .venv\Scripts\pythonw.exe
  pause
  exit /b 1
)
netstat -ano | findstr /R /C:"127.0.0.1:8503 .*LISTENING" >nul
if not errorlevel 1 (
  curl -s -m 2 http://127.0.0.1:8503/api/ui/alive | findstr /X /C:"1" >nul
  if not errorlevel 1 (
    echo 网页服务已在运行且旧网页仍开着，不重复打开浏览器
    exit /b 0
  )
  start "" "http://127.0.0.1:8503"
  exit /b 0
)
start "" ".venv\Scripts\pythonw.exe" -m app.server
exit /b 0