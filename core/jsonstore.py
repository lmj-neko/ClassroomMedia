# core/jsonstore.py — JSON 读写 + 文件锁
import json
import os
import threading

from core.paths import data_root

_lock = threading.RLock()


def _file_path(name: str) -> str:
    return os.path.join(data_root(), name)


def read_json(name: str, default=None):
    """读取数据目录下 JSON；文件不存在时落盘默认值并返回。"""
    from core import defaults
    with _lock:
        p = _file_path(name)
        if default is None:
            default = defaults.get_default(name)
        if not os.path.exists(p):
            write_json(name, default)
            return default
        try:
            with open(p, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            # 文件损坏时返回默认值，不覆盖，等待用户修复
            return default


def write_json(name: str, data) -> None:
    """原子写入：先写 .tmp 再 os.replace，配合锁保证跨线程一致。"""
    with _lock:
        p = _file_path(name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, p)


def update_json(name: str, patch: dict):
    """局部更新顶层键。"""
    with _lock:
        data = read_json(name)
        if isinstance(data, dict):
            data.update(patch)
            write_json(name, data)
        return data
