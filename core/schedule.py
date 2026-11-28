# core/schedule.py — 作息/课表查询（7 天结构）
# 对外接口保持与旧版一致：current_period / next_period / minutes_to_next /
# is_in_class / state_key，返回的 p 额外带 course / teacher 字段。
import datetime
from core.jsonstore import read_json

DAY_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
DAY_CN = {'mon': '周一', 'tue': '周二', 'wed': '周三', 'thu': '周四',
          'fri': '周五', 'sat': '周六', 'sun': '周日'}


def _today_key(now=None):
    now = now or datetime.datetime.now()
    return DAY_KEYS[now.weekday()]


def _today_periods(now=None):
    data = read_json('schedule.json')
    if not data.get('enabled', True):
        return []
    days = data.get('days') or {}
    return days.get(_today_key(now)) or []


def _parse_hm(s):
    try:
        h, m = str(s).split(':')
        return int(h) * 60 + int(m)
    except (ValueError, AttributeError, TypeError):
        return None


def _now_min(now):
    return now.hour * 60 + now.minute


def current_period(now=None):
    now = now or datetime.datetime.now()
    cur = _now_min(now)
    for p in _today_periods(now):
        s, e = _parse_hm(p.get('start')), _parse_hm(p.get('end'))
        if s is None or e is None:
            continue
        if s <= cur < e:
            return p
    return None


def next_period(now=None):
    now = now or datetime.datetime.now()
    cur = _now_min(now)
    best, best_s = None, None
    for p in _today_periods(now):
        s = _parse_hm(p.get('start'))
        if s is None or s <= cur:
            continue
        if best_s is None or s < best_s:
            best, best_s = p, s
    return best


def minutes_to_next(now=None):
    now = now or datetime.datetime.now()
    nxt = next_period(now)
    if not nxt:
        return None
    s = _parse_hm(nxt.get('start'))
    if s is None:
        return None
    return max(0, s - _now_min(now))


def is_in_class(now=None):
    """当前处于非自习课上课时段（用于禁用强/紧急通知）。"""
    p = current_period(now)
    return bool(p and p.get('type') != 'selfstudy')


def state_key(now=None):
    """返回 class:no / selfstudy:no / break / off，供 GUI 与前端状态 pill 使用。"""
    now = now or datetime.datetime.now()
    p = current_period(now)
    if p:
        return ('selfstudy:' if p.get('type') == 'selfstudy' else 'class:') + str(p.get('no', ''))
    if _today_periods(now):
        return 'break'
    return 'off'