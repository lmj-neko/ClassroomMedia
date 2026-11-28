# core/audio.py — 提示音 + TTS 播放（wav 走 winsound，mp3 走 MCI，零第三方依赖）
import ctypes
import os
import sys
import uuid

import winsound

from core.jsonstore import read_json

_winmm = ctypes.windll.winmm if sys.platform == 'win32' else None


def play_cue():
    cfg = read_json('config.json')
    mode = cfg.get('cue_mode', 'wav')
    if mode == 'beep':
        try:
            winsound.Beep(880, 350)
        except Exception:
            pass
    elif mode == 'bell':
        try:
            sys.stdout.write('\a')
            sys.stdout.flush()
        except Exception:
            pass
    else:
        wav = cfg.get('cue_wav') or _default_beep()
        if wav and os.path.exists(wav):
            try:
                winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC)
            except Exception:
                pass


def _default_beep():
    try:
        from core.paths import asset
        p = asset('beep.wav')
        return p if os.path.exists(p) else ''
    except Exception:
        return ''


def play_file(path):
    """同步播放。wav 用 winsound，mp3 用 MCI。失败抛异常。"""
    if not path or not os.path.exists(path):
        raise FileNotFoundError(f'音频文件不存在: {path}')
    ext = path.lower().rsplit('.', 1)[-1] if '.' in path else ''
    if ext == 'wav':
        winsound.PlaySound(path, winsound.SND_FILENAME)
        return
    _play_via_mci(path)


def _play_via_mci(path):
    if _winmm is None:
        raise RuntimeError('MCI 仅 Windows 可用')
    alias = 'cm_' + uuid.uuid4().hex[:8]
    buf = ctypes.create_unicode_buffer(1024)

    def send(cmd):
        return _winmm.mciSendStringW(cmd, buf, 1024, 0)

    def errtext(rc):
        eb = ctypes.create_unicode_buffer(512)
        try:
            _winmm.mciGetErrorStringW(rc, eb, 512)
        except Exception:
            pass
        return eb.value

    # 优先按 mpegvideo 打开（对 mp3 最稳），失败再退化到默认
    rc = send(f'open "{path}" type mpegvideo alias {alias}')
    if rc != 0:
        rc = send(f'open "{path}" alias {alias}')
        if rc != 0:
            raise RuntimeError(f'MCI open 失败 rc={rc} ({errtext(rc)}) file={path}')

    try:
        rc = send(f'play {alias} wait')
        if rc != 0:
            raise RuntimeError(f'MCI play 失败 rc={rc} ({errtext(rc)})')
    finally:
        send(f'close {alias}')