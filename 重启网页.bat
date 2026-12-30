@echo off
setlocal
cd /d "%~dp0"
call "%~dp0Í£Ö¹ÍøÒ³.bat"
if errorlevel 1 (
  echo Í£Ö¹ÍøÒ³Ê§°Ü£¬Î´Æô¶¯ÐÂ·þÎñ
  pause
  exit /b 1
)
call "%~dp0Æô¶¯ÍøÒ³.bat"
if errorlevel 1 (
  echo Æô¶¯ÍøÒ³Ê§°Ü
  pause
  exit /b 1
)
echo ÍøÒ³ÒÑÖØÆô
timeout /t 2 >nul
endlocal
