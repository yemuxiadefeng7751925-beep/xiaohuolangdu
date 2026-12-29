@echo off
chcp 936 >nul
cd /d "%~dp0"
if exist ".cache\ui_alive.json" del /q ".cache\ui_alive.json"
set "KILLED="
for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:"127.0.0.1:8503 .*LISTENING"') do (
  taskkill /PID %%a /T /F >nul 2>nul
  set "KILLED=1"
)
if defined KILLED (
  echo 网页服务已停止，标注模型与语音服务已一并关闭
) else (
  echo 网页服务当前没有运行
)
timeout /t 2 >nul