# -*- coding: utf-8 -*-
# install.py — 安装程序：复制文件、写注册表自启、建快捷方式、初始化数据
import os
import shutil
import subprocess
import sys
import winreg

APP_NAME = 'ClassroomMedia'
IS_FROZEN = getattr(sys, 'frozen', False)


def _target_root() -> str:
    base = os.environ.get('LOCALAPPDATA', os.path.expanduser('~'))
    return os.path.join(base, APP_NAME)


def copy_program() -> str:
    """把程序文件夹复制到 %LOCALAPPDATA%\\ClassroomMedia"""
    dst = _target_root()
    if IS_FROZEN:
        # Setup.exe（--onefile + --add-data "dist\ClassroomMedia;payload"）：优先取嵌入产物
        payload = os.path.join(getattr(sys, '_MEIPASS', ''), 'payload')
        if os.path.isdir(payload):
            src = payload
        else:
            # onedir 直跑：sys.executable 同级即整个产物目录
            src = os.path.dirname(sys.executable)
        if os.path.normcase(src) != os.path.normcase(dst):
            if os.path.exists(dst):
                shutil.rmtree(dst)
            shutil.copytree(src, dst,
                            ignore=shutil.ignore_patterns('Setup.exe', '__pycache__'))
    else:
        src = os.path.dirname(os.path.abspath(__file__))
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns('__pycache__', 'build', 'dist', 'data'))
    exe = os.path.join(dst, APP_NAME + '.exe')
    return exe if os.path.exists(exe) else os.path.join(dst, 'main.py')


def set_autostart(exe_path: str):
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        r'Software\Microsoft\Windows\CurrentVersion\Run',
        0, winreg.KEY_SET_VALUE
    )
    try:
        if exe_path.lower().endswith('.py'):
            exe = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{exe}" "{exe_path}"')
        else:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{exe_path}"')
    finally:
        winreg.CloseKey(key)


def _startup_folder() -> str:
    return os.path.join(os.environ.get('APPDATA', os.path.expanduser('~')),
                        'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup')


def create_shortcut(target: str):
    """优先 pywin32/wscript 建 .lnk；失败退化为启动文件夹放 .bat"""
    name = APP_NAME
    try:
        import win32com.client  # type: ignore
        lnk_path = os.path.join(_startup_folder(), name + '.lnk')
        shell = win32com.client.Dispatch('WScript.Shell')
        sc = shell.CreateShortcut(lnk_path)
        icon = os.path.join(os.path.dirname(target), 'assets', 'app.ico')
        sc.Targetpath = target
        sc.WorkingDirectory = os.path.dirname(target)
        if os.path.exists(icon):
            sc.IconLocation = icon
        sc.save()
        return lnk_path
    except Exception:
        pass
    try:
        ps = (f'$ws=New-Object -ComObject WScript.Shell;'
              f'$sc=$ws.CreateShortcut("{os.path.join(_startup_folder(), name + '.lnk')}");'
              f'$sc.TargetPath="{target}";$sc.WorkingDirectory="{os.path.dirname(target)}";$sc.Save()')
        subprocess.run(['powershell', '-NonInteractive', '-Command', ps],
                       timeout=20, check=True, capture_output=True)
        return os.path.join(_startup_folder(), name + '.lnk')
    except Exception:
        bat = os.path.join(_startup_folder(), name + '.bat')
        with open(bat, 'w', encoding='gbk') as f:
            f.write(f'@echo off\r\nstart "" "{target}"\r\n')
        return bat


def init_data():
    """初始化 %APPDATA%\\ClassroomMedia 默认数据（存在则不动）"""
    base = os.environ.get('APPDATA', os.path.expanduser('~'))
    dst = os.path.join(base, APP_NAME)
    os.makedirs(dst, exist_ok=True)
    from core import defaults, jsonstore  # 复用读写
    for name in ('config.json', 'schedule.json', 'duty.json', 'notices.json', 'state.json'):
        p = os.path.join(dst, name)
        if not os.path.exists(p):
            jsonstore.write_json(name, defaults.get_default(name))
    return dst


def write_uninstall_info(exe_path: str):
    key = winreg.CreateKey(
        winreg.HKEY_CURRENT_USER,
        'Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\' + APP_NAME)
    try:
        winreg.SetValueEx(key, 'DisplayName', 0, winreg.REG_SZ, '教室多媒体值守 ClassroomMedia')
        winreg.SetValueEx(key, 'UninstallString', 0, winreg.REG_SZ,
                          f'"{exe_path}" --uninstall' if exe_path.lower().endswith('.exe')
                          else f'"{sys.executable}" "{os.path.join(os.path.dirname(__file__), "uninstall.py")}"')
        winreg.SetValueEx(key, 'DisplayIcon', 0, winreg.REG_SZ, exe_path)
        winreg.SetValueEx(key, 'NoModify', 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, 'NoRepair', 0, winreg.REG_DWORD, 1)
    finally:
        winreg.CloseKey(key)


def run_wizard():
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.title('ClassroomMedia 安装向导')
    root.geometry('420x230')
    result = {'ok': False}

    tk.Label(root, text='教室多媒体值守系统', font=('Microsoft YaHei', 15, 'bold')).pack(pady=(20, 4))
    tk.Label(root, text=f'将安装到：{_target_root()}\n并设置开机自启（当前用户，无需管理员）',
             fg='#555', justify='left').pack(pady=8)

    autostart_var = tk.BooleanVar(value=True)
    tk.Checkbutton(root, text='开机自动启动', variable=autostart_var).pack()

    def do_install():
        try:
            exe = copy_program()
            if autostart_var.get():
                set_autostart(exe)
            create_shortcut(exe)
            init_data()
            write_uninstall_info(exe)
            messagebox.showinfo('完成', '安装成功！程序已启动，重启后也会自动运行。', parent=root)
            result['ok'] = True
            root.destroy()
        except Exception as e:
            messagebox.showerror('安装失败', f'{e}\n\n若机房策略阻止，请改用免安装便携包 run.bat',
                                 parent=root)

    tk.Button(root, text='立即安装', command=do_install, bg='#238636', fg='white',
              font=('Microsoft YaHei', 11), padx=24, pady=6).pack(pady=14)
    root.mainloop()
    return result['ok']


if __name__ == '__main__':
    if '--silent' in sys.argv:
        exe = copy_program()
        set_autostart(exe)
        create_shortcut(exe)
        init_data()
        write_uninstall_info(exe)
    else:
        if run_wizard():
            # 安装完立即启动主程序
            target = os.path.join(_target_root(), APP_NAME + '.exe')
            if os.path.exists(target):
                subprocess.Popen([target], close_fds=True)
