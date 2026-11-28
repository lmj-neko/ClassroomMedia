# main.py — 双线程入口：Tk主线程 + Flask守护线程
import os
import sys
import threading

# 保证以项目根为导入基准（源码运行时）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _ensure_single_instance() -> bool:
    """Windows 命名互斥量，防止开机自启 + 手动双击重复运行"""
    if sys.platform != 'win32':
        return True
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.CreateMutexW(None, False, 'ClassroomMedia_SingleInstance')
        return kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def start_web():
    from web.app import run_server
    try:
        run_server()
    except Exception as e:
        # 端口被占用等异常不应带崩 GUI
        try:
            with open(os.path.join(os.path.expanduser('~'), 'ClassroomMedia_web.log'), 'a',
                      encoding='utf-8') as f:
                f.write(f'[web] {e}\n')
        except OSError:
            pass


def main():
    if not _ensure_single_instance():
        return
    t = threading.Thread(target=start_web, daemon=True, name='flask-server')
    t.start()
    from gui.app import main as gui_main
    gui_main()


if __name__ == '__main__':
    main()
