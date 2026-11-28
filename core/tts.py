# core/tts.py — edge-tts 后台事件循环，兼容 rate/pitch/volume
import asyncio
import os
import threading
import uuid

import edge_tts

from core.audio import play_file
from core.paths import data_root

_loop = asyncio.new_event_loop()
_thread = None


def _ensure_loop():
    global _thread
    if _thread is None or not _thread.is_alive():
        _thread = threading.Thread(target=_loop.run_forever, daemon=True, name='tts-loop')
        _thread.start()


def speak(text, voice, rate='+0%', pitch='+0Hz', volume='+0%', on_done=None):
    """非阻塞。on_done 保证在播放完成/失败后都会调一次。"""
    if not text:
        if on_done:
            try:
                on_done()
            except Exception:
                pass
        return
    _ensure_loop()
    fut = asyncio.run_coroutine_threadsafe(
        _synth_and_play(text, voice, rate, pitch, volume), _loop
    )
    if on_done:
        fut.add_done_callback(lambda _f: _safe_call(on_done))


def _safe_call(fn):
    try:
        fn()
    except Exception:
        pass


async def _synth_and_play(text, voice, rate, pitch, volume):
    cache_dir = os.path.join(data_root(), 'tts_cache')
    os.makedirs(cache_dir, exist_ok=True)
    tmp = os.path.join(cache_dir, f'{uuid.uuid4().hex}.mp3')
    try:
        communicate = edge_tts.Communicate(
            text, voice, rate=rate, pitch=pitch, volume=volume
        )
        await communicate.save(tmp)
        # 播放（同步，但在后台事件循环线程里无碍）
        play_file(tmp)
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


def list_voices_async(callback):
    """异步获取中文音色，回调在后台线程调用，UI 层自行 after(0, ...)"""
    _ensure_loop()

    async def _get():
        return await edge_tts.list_voices()

    fut = asyncio.run_coroutine_threadsafe(_get(), _loop)
    def _done(f):
        try:
            callback(f.result())
        except Exception:
            _safe_call(lambda: callback(None))
    fut.add_done_callback(_done)