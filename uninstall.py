# uninstall.py — ClassroomMedia 一键卸载（安全强力版）
import os
import sys
import subprocess
import tkinter as tk
from tkinter import messagebox, filedialog

APP_NAME = "ClassroomMedia"

def main():
    root = tk.Tk()
    root.withdraw()
    
    # 判断是否为源码环境
    is_frozen = getattr(sys, 'frozen', False)
    
    if not is_frozen:
        # 源码环境测试逻辑
        ans = messagebox.askyesnocancel("源码环境测试", 
            "当前是源码运行环境。\n"
            "点击【是】：测试清理你已安装的 ClassroomMedia 目录。\n"
            "点击【否】：仅清理本地数据 (%APPDATA%)。\n"
            "点击【取消】：退出。")
        if ans is None:
            return
        elif ans is False:
            appdata = os.environ.get('APPDATA', '')
            if appdata:
                data_dir = os.path.join(appdata, APP_NAME)
                if os.path.exists(data_dir):
                    import shutil
                    shutil.rmtree(data_dir, ignore_errors=True)
                    messagebox.showinfo("完成", f"已清理用户数据目录：\n{data_dir}")
                else:
                    messagebox.showinfo("提示", "未找到用户数据目录，无需清理。")
            return
        else:
            # 用户点“是”，让他选择之前安装的目录
            install_dir = filedialog.askdirectory(title="请选择要强制卸载的 ClassroomMedia 安装目录")
            if not install_dir:
                return
    else:
        # 打包后的标准卸载流程
        if not messagebox.askyesno("确认卸载", "确定要完全卸载 ClassroomMedia 吗？\n这将会删除所有课表和配置数据。"):
            return
        install_dir = os.path.dirname(sys.executable)

    # ===== 以下为通用强力清理逻辑 =====
    appdata = os.environ.get('APPDATA', '')
    data_dir = os.path.join(appdata, APP_NAME) if appdata else ""
    
    temp_bat = os.path.join(os.environ.get('TEMP', 'C:\\'), "cm_force_uninstall.bat")
    log_file = os.path.join(os.environ.get('TEMP', 'C:\\'), "cm_uninstall.log")
    
    bat_content = f"""@echo off
chcp 65001 >nul
cd /d "%TEMP%"

echo [%date% %time%] 开始执行卸载... > "{log_file}"

echo 正在结束后台进程... >> "{log_file}"
taskkill /F /IM ClassroomMedia.exe /T >> "{log_file}" 2>&1
timeout /t 2 /nobreak >nul

echo 正在清理开机自启动项... >> "{log_file}"
reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" /v "{APP_NAME}" /f >> "{log_file}" 2>&1

echo 正在删除用户数据目录... >> "{log_file}"
if exist "{data_dir}" (
    rmdir /s /q "{data_dir}"
)

echo 正在删除安装目录 ({install_dir})... >> "{log_file}"
set /a retry=0
:del_dir
if exist "{install_dir}" (
    rmdir /s /q "{install_dir}"
    if exist "{install_dir}" (
        set /a retry+=1
        if %retry% lss 5 (
            timeout /t 1 /nobreak >nul
            goto del_dir
        )
    )
)

echo [%date% %time%] 卸载结束。 >> "{log_file}"
del "%~f0"
"""

    try:
        with open(temp_bat, "w", encoding="gbk") as f:
            f.write(bat_content)
    except Exception as e:
        messagebox.showerror("错误", f"无法生成卸载脚本，请检查杀毒软件是否拦截。\n详细错误：{e}")
        return

    messagebox.showinfo("卸载中", f"程序即将退出并自动删除以下目录：\n{install_dir}\n\n如果 10 秒后文件夹依然存在，请查看 C:\\Windows\\Temp\\cm_uninstall.log 日志。")
    
    try:
        subprocess.Popen(f'cmd.exe /c "{temp_bat}"', creationflags=0x08000000)
    except Exception as e:
        messagebox.showerror("错误", f"启动卸载脚本失败：{e}")
        return
        
    sys.exit(0)

if __name__ == '__main__':
    main()