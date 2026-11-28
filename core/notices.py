# core/notices.py
import datetime
import uuid

from core.jsonstore import read_json, write_json

LEVELS = ('normal', 'strong', 'urgent')
DEFAULT_DURATION_MIN = 30


def _load():
    data = read_json('notices.json')
    if not isinstance(data, dict):
        data = {'items': []}
    data.setdefault('items', [])
    return data


def _save(data):
    write_json('notices.json', data)


def _now():
    return datetime.datetime.now()


def _parse(iso):
    try:
        return datetime.datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None


def _expired(n, now):
    exp = _parse(n.get('expires_at'))
    return bool(exp and exp <= now)


def purge_expired():
    data = _load()
    now = _now()
    before = len(data['items'])
    data['items'] = [n for n in data['items'] if not _expired(n, now)]
    if len(data['items']) != before:
        _save(data)
    return data


def list_notices():
    return purge_expired()['items']


def active_notices():
    # scheduled_at 支持预留，到时前不激活
    now = _now()
    out = []
    for n in purge_expired()['items']:
        st = _parse(n.get('scheduled_at')) if n.get('scheduled_at') else None
        if st and st > now:
            continue
        out.append(n)
    return out


def add_notice(text, level, duration_min, scheduled_at=None, repeat=1):
    data = _load()
    now = _now()
    try:
        dur = max(1, int(duration_min))
    except (TypeError, ValueError):
        dur = DEFAULT_DURATION_MIN
    n = {
        'id': uuid.uuid4().hex[:12],
        'text': str(text),
        'level': level if level in LEVELS else 'normal',
        'created_at': now.isoformat(timespec='seconds'),
        'expires_at': (now + datetime.timedelta(minutes=dur)).isoformat(timespec='seconds'),
        'repeat': max(1, int(repeat or 1)),
        'played': 0,
        'banner_shown': False,
        'scheduled_at': scheduled_at,
    }
    data['items'].append(n)
    _save(data)
    return n


def cancel_notice(nid):
    data = _load()
    before = len(data['items'])
    data['items'] = [n for n in data['items'] if n.get('id') != nid]
    changed = len(data['items']) != before
    if changed:
        _save(data)
    return changed


def mark_played(nid):
    data = _load()
    for n in data['items']:
        if n.get('id') == nid:
            n['played'] = int(n.get('played', 0)) + 1
            _save(data)
            return True
    return False


def mark_banner_shown(nid):
    data = _load()
    for n in data['items']:
        if n.get('id') == nid:
            n['banner_shown'] = True
            _save(data)
            return True
    return False