# core/msgbus.py — Flask 线程与 Tk 主线程之间的消息总线
import queue

# 元素: {'type': 'dev_msg', 'text': str, 'seconds': int, 'speak': bool}
gui_queue: 'queue.Queue[dict]' = queue.Queue()


def post_dev_message(text: str, seconds: int = 10, speak: bool = False):
    gui_queue.put({'type': 'dev_msg', 'text': str(text), 'seconds': int(seconds), 'speak': bool(speak)})
