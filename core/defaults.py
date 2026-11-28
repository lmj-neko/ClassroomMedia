# core/defaults.py — 各数据文件的默认内容
DEFAULT_CONFIG = {
    "school_name": "高二(3)班",
    "voice": "zh-CN-XiaoxiaoNeural",
    "tts_rate": "+0%",
    "tts_pitch": "+0Hz",
    "tts_volume": "+0%",
    "cue_mode": "wav",          # beep | bell | wav
    "cue_wav": "",              # 空 = 用内置 assets/beep.wav
    "web_port": 8000,
    "admin_key": "class2026",   # 普通密钥（登录页切换“普通模式”使用）
    "broadcast_next": True,     # 上下课自动播报
    "broadcast_duty": True,     # 每日值日播报
    "duty_bell": "07:30",       # 值日播报时间
}

DEFAULT_SCHEDULE = {
    "enabled": True,
    "periods": [
        {"no": "早读",   "start": "07:40", "end": "08:10", "type": "selfstudy"},
        {"no": "第1节", "start": "08:20", "end": "09:00", "type": "class"},
        {"no": "第2节", "start": "09:10", "end": "09:50", "type": "class"},
        {"no": "第3节", "start": "10:00", "end": "10:40", "type": "class"},
        {"no": "第4节", "start": "10:50", "end": "11:30", "type": "class"},
        {"no": "第5节", "start": "14:00", "end": "14:40", "type": "class"},
        {"no": "第6节", "start": "14:50", "end": "15:30", "type": "class"},
        {"no": "第7节", "start": "15:40", "end": "16:20", "type": "class"},
        {"no": "自习1", "start": "19:00", "end": "19:45", "type": "selfstudy"},
        {"no": "自习2", "start": "19:55", "end": "20:40", "type": "selfstudy"},
    ],
}

DEFAULT_DUTY = {
    "order": ["101寝", "102寝", "103寝", "104寝", "105寝", "106寝", "107寝", "108寝"],
    "current": "101寝",
    "skip_next_rotate": False,
    "override": None,
}

DEFAULT_NOTICES = {"notices": []}

DEFAULT_STATE = {
    "last_duty_date": None,
    "last_day_key": None,
}

_MAP = {
    "config.json": DEFAULT_CONFIG,
    "schedule.json": DEFAULT_SCHEDULE,
    "duty.json": DEFAULT_DUTY,
    "notices.json": DEFAULT_NOTICES,
    "state.json": DEFAULT_STATE,
}


def get_default(name: str):
    import copy
    return copy.deepcopy(_MAP.get(name, {}))
