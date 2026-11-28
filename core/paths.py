# core/paths.py
import os
import sys


def resource_root() -> str:
    """只读资源根：打包后 = sys._MEIPASS（onedir 下即 _internal），源码运行 = 项目根"""
    if getattr(sys, 'frozen', False):
        return getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def data_root() -> str:
    """可写数据根：打包后 = %APPDATA%\\ClassroomMedia，源码运行 = 项目/data"""
    if getattr(sys, 'frozen', False):
        base = os.environ.get('APPDATA', os.path.expanduser('~'))
        p = os.path.join(base, 'ClassroomMedia')
    else:
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
    os.makedirs(p, exist_ok=True)
    return p


def template_dir():
    return os.path.join(resource_root(), 'web', 'templates')


def static_dir():
    return os.path.join(resource_root(), 'web', 'static')


def asset(name: str) -> str:
    return os.path.join(resource_root(), 'assets', name)
