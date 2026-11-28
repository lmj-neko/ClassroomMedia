# core/auth.py
import random
import time

_cache = {'a': '', 'b': '', 'c': 0, 'd': 0, 'answer': 0, 'ts': 0}
FAIL_COUNT = 0
FAIL_THRESHOLD = 3
TTL = 300
_secret = None


def _fib(n):
    x, y = 1, 1
    for _ in range(max(0, n - 1)):
        x, y = y, x + y
    return x    # _fib(1)=1, _fib(2)=1, _fib(3)=2 ... _fib(8)=21


def _hamming(a, b):
    return sum(c1 != c2 for c1, c2 in zip(a, b))


def new_challenge(force=False):
    global FAIL_COUNT
    now = time.time()
    if not force and _cache['a'] and now - _cache['ts'] < TTL:
        return dict(_cache)
    n = random.randint(10, 15)
    a = ''.join(random.choice('01') for _ in range(n))
    k = random.randint(0, 4)
    pos = random.sample(range(n), k)
    b = list(a)
    for i in pos:
        b[i] = '1' if b[i] == '0' else '0'
    b = ''.join(b)
    # 保证 H+c <= 8，斐波那契输入不超过第 8 项
    c = random.randint(1, 8 - k)
    d = random.choice([2, 4, 6, 8])
    ans = _fib(k + c) + (d // 2) ** 2
    _cache.update(a=a, b=b, c=c, d=d, answer=ans, ts=now)
    FAIL_COUNT = 0
    return dict(_cache)


def challenge_public():
    """给前端展示，**必须**含 c 和 d；隐藏 answer。"""
    ch = new_challenge()
    return {'a': ch['a'], 'b': ch['b'], 'c': ch['c'], 'd': ch['d']}


def check_dynamic(user_input):
    global FAIL_COUNT
    if time.time() - _cache['ts'] > TTL:
        new_challenge(force=True)
        return False
    try:
        ok = int(str(user_input).strip()) == int(_cache['answer'])
    except (TypeError, ValueError):
        ok = False
    if not ok:
        FAIL_COUNT += 1
        if FAIL_COUNT >= FAIL_THRESHOLD:
            new_challenge(force=True)
    else:
        FAIL_COUNT = 0
    return ok


def check_normal(user_input):
    from core.jsonstore import read_json
    try:
        key = str(read_json('config.json').get('admin_key', '123456abc'))
    except Exception:
        key = '123456abc'
    return str(user_input or '').strip() == key


def secret_token():
    global _secret
    if _secret is None:
        _secret = ''.join(random.choice('0123456789abcdef') for _ in range(32))
    return _secret