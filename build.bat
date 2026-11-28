@echo off
rem build.bat — PyInstaller 打包脚本（生成 dist\ClassroomMedia\）
chcp 65001 >nul
cd /d %~dp0

pyinstaller main.py ^
  --name ClassroomMedia ^
  --onedir ^
  --windowed ^
  --add-data "web\templates;web\templates" ^
  --add-data "web\static;web\static" ^
  --add-data "assets;assets" ^
  --hidden-import edge_tts ^
  --hidden-import flask ^
  --hidden-import qrcode ^
  --hidden-import PIL ^
  --collect-all edge_tts ^
  --icon assets\app.ico ^
  --clean -y

if %errorlevel% neq 0 (
  echo [错误] 打包失败，请确认已安装 pyinstaller 与依赖
  pause
  exit /b 1
)

echo.
echo 打包完成：dist\ClassroomMedia\ClassroomMedia.exe
pause
