# core/duty.py — 值日轮转、跳过/校准/个人值日
import datetime

from core.jsonstore import read_json, write_json


def current_duty():
    cfg = read_json('config.json')  # noqa: F841  预留
    duty = read_json('duty.json')
    state = read_json('state.json')
    today = datetime.date.today().isoformat()
    last = state.get('last_duty_date')
    if last == today:
        return duty['current']
    # 跨日轮转：从 order 取下一个；若前一天被“跳过”则保持原 current
    if duty.get('skip_next_rotate'):
        duty['skip_next_rotate'] = False
    else:
        order = duty.get('order') or []
        if order:
            cur = duty.get('current')
            idx = (order.index(cur) + 1) % len(order) if cur in order else 0
            duty['current'] = order[idx]
    # 跨日清除个人值日覆盖
    ov = duty.get('override')
    if ov and ov.get('date') != today:
        duty['override'] = None
    state['last_duty_date'] = today
    write_json('duty.json', duty)
    write_json('state.json', state)
    return duty['current']


def skip_today():
    """今日寝室推迟到次日：标记下次不轮转"""
    duty = read_json('duty.json')
    duty['skip_next_rotate'] = True
    write_json('duty.json', duty)


def calibrate(dorm: str):
    duty = read_json('duty.json')
    duty['current'] = dorm
    duty['skip_next_rotate'] = False
    write_json('duty.json', duty)


def set_personal(dorm_text: str):
    """个人值日：显示个人/几个人，寝室顺延到次日"""
    duty = read_json('duty.json')
    duty['override'] = {'text': dorm_text, 'date': datetime.date.today().isoformat()}
    duty['skip_next_rotate'] = True
    write_json('duty.json', duty)


def clear_personal():
    duty = read_json('duty.json')
    duty['override'] = None
    write_json('duty.json', duty)


def display_text():
    current_duty()  # 触发跨日轮转
    duty = read_json('duty.json')
    ov = duty.get('override')
    if ov and ov.get('date') == datetime.date.today().isoformat():
        return ov['text']
    return f"{duty['current']} 寝室"


def set_order(order: list):
    duty = read_json('duty.json')
    duty['order'] = [str(x).strip() for x in order if str(x).strip()]
    if duty['current'] not in duty['order'] and duty['order']:
        duty['current'] = duty['order'][0]
    write_json('duty.json', duty)
