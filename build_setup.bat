@echo off
chcp 65001 >nul
cd /d %~dp0

echo ==========================================
echo 1. 清理旧产物...
if exist dist\ClassroomMedia rmdir /S /Q dist\ClassroomMedia
if exist build rmdir /S /Q build
if exist dist\Setup.exe del /Q dist\Setup.exe

echo ==========================================
echo 2. 正在打包主程序 (ClassroomMedia)...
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
  --clean -y

if %errorlevel% neq 0 (
  echo [错误] 主程序打包失败！
  pause
  exit /b 1
)

echo ==========================================
echo 3. 正在制作安装包 (Setup.exe)...
pyinstaller setup.py ^
  --name Setup ^
  --onefile ^
  --windowed ^
  --add-data "dist\ClassroomMedia;payload\ClassroomMedia" ^
  --clean -y

if %errorlevel% neq 0 (
  echo [错误] 安装包制作失败！
  pause
  exit /b 1
)

echo.
echo ==========================================
echo 打包完成！
echo 请将 dist\Setup.exe 拷贝到教室多媒体电脑运行即可。
echo ==========================================
pause