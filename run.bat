@echo off
rem run.bat — 免安装便携包启动脚本（配合 PortableRuntime 嵌入式 Python 使用）
rem 目录结构：
rem   PortableRuntime\python.exe        (Python 3.11 embeddable)
rem   PortableRuntime\python311._pth    (加入 lib 和 ..)
rem   PortableRuntime\lib\              (开发机 pip install --target 的依赖)
rem   ClassroomMedia\                   (源码或 dist 产物)
chcp 65001 >nul
cd /d %~dp0

if exist PortableRuntime\python.exe (
  PortableRuntime\python.exe main.py
) else (
  echo [提示] 未找到 PortableRuntime，回退使用系统 Python
  py -3 main.py
)
pause
