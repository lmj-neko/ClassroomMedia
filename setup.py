# setup.py — ClassroomMedia 安装向导
import os
import sys
import shutil
import winreg
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP_NAME = "ClassroomMedia"
IS_FROZEN = getattr(sys, 'frozen', False)

class SetupWizard:
    def __init__(self, root):
        self.root = root
        self.root.title("ClassroomMedia 安装向导")
        self.root.geometry("500x300")
        self.root.resizable(False, False)
        
        # 默认安装路径
        self.default_dir = os.path.join(os.environ.get('LOCALAPPDATA', 'C:\\'), APP_NAME)
        
        self._build_ui()

    def _build_ui(self):
        tk.Label(self.root, text="教室多媒体值守系统", font=("Microsoft YaHei", 16, "bold")).pack(pady=(20, 10))
        tk.Label(self.root, text="本程序将安装到您的电脑，并设置开机自启动。", fg="#666").pack()
        
        path_frame = tk.Frame(self.root)
        path_frame.pack(fill='x', padx=30, pady=20)
        
        tk.Label(path_frame, text="安装路径：").pack(side='left')
        self.path_var = tk.StringVar(value=self.default_dir)
        tk.Entry(path_frame, textvariable=self.path_var, width=40).pack(side='left', padx=5)
        tk.Button(path_frame, text="浏览...", command=self._choose_dir).pack(side='left')
        
        self.autostart_var = tk.BooleanVar(value=True)
        tk.Checkbutton(self.root, text="开机自动启动", variable=self.autostart_var).pack(pady=5)
        
        tk.Button(self.root, text="立即安装", bg="#238636", fg="white", font=("Microsoft YaHei", 12),
                  width=15, command=self._install).pack(pady=20)

    def _choose_dir(self):
        d = filedialog.askdirectory(initialdir=os.path.dirname(self.path_var.get()))
        if d:
            self.path_var.set(os.path.join(d, APP_NAME))

    def _install(self):
        target = self.path_var.get().strip()
        if not target:
            return messagebox.showerror("错误", "请选择安装路径")
            
        self.root.config(cursor="wait")
        self.root.update()
        
        try:
            self._do_install(target)
            messagebox.showinfo("完成", "安装成功！程序已启动。")
            self.root.destroy()
        except Exception as e:
            messagebox.showerror("安装失败", str(e))
        finally:
            self.root.config(cursor="")

    def _do_install(self, target):
        # 1. 复制文件
        if getattr(sys, 'frozen', False):
            # PyInstaller 单文件运行时，解压后的资源在 sys._MEIPASS
            payload = os.path.join(sys._MEIPASS, "payload", APP_NAME)
        else:
            payload = os.path.join(os.path.dirname(__file__), "dist", APP_NAME)
            
        if not os.path.exists(payload):
            raise FileNotFoundError(f"未找到源文件：{payload}")

        if os.path.exists(target):
            shutil.rmtree(target, ignore_errors=True)
        os.makedirs(target, exist_ok=True)
        
        for item in os.listdir(payload):
            src = os.path.join(payload, item)
            dst = os.path.join(target, item)
            if os.path.isdir(src):
                shutil.copytree(src, dst)
            else:
                shutil.copy2(src, dst)
                
        exe_path = os.path.join(target, f"{APP_NAME}.exe")
        
        # 2. 写注册表自启
        if self.autostart_var.get():
            try:
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run', 0, winreg.KEY_SET_VALUE)
                winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{exe_path}"')
                winreg.CloseKey(key)
            except Exception as e:
                print("写注册表失败:", e)

        # 3. 启动主程序
        if os.path.exists(exe_path):
            subprocess.Popen([exe_path], close_fds=True)

if __name__ == '__main__':
    root = tk.Tk()
    app = SetupWizard(root)
    root.mainloop()