# gui/app.py
import datetime
import tkinter as tk
import json
import os
import random

from core import duty, notices, schedule, tts
from core.audio import play_cue
from core.jsonstore import read_json
from core.msgbus import gui_queue
from core.extras import start_weather_thread, get_weather_text
from core.paths import data_root
from gui.bar import (
    BG_DAY_RGB, BG_NIGHT_RGB, TEXT_DAY, TEXT_NIGHT,
    NoticeBanner, SecondBar, Toast, TopBar,
)

TICK_MS = 1000
SECOND_BAR_DWELL = 6      # 长条2每段停留秒数


def _is_daytime(now):
    return 6 <= now.hour < 18


def _remain_min(period, now):
    if not period:
        return None
    end_m = schedule._parse_hm(period.get('end'))
    if end_m is None:
        return None
    return max(0, end_m - (now.hour * 60 + now.minute))


def _course_name(period):
    if not period:
        return ''
    return period.get('course') or period.get('no', '')


class ClassroomApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        
        # 启动天气后台线程
        start_weather_thread()
        
        self.top = TopBar(self.root, on_open_settings=self.open_settings)
        self.second = SecondBar(self.root, on_open_settings=self.open_settings)
        self.toast = Toast(self.root)
        self.banner = NoticeBanner(self.root)
        self.settings_win = None

        self.speaking = False
        self.last_state = None
        self.temp_until = None
        self.notified_pre = set()
        self.duty_bcast_date = None
        self._last_theme = None
        self._last_second_texts = []
        
        # 名言列表缓存，每次轮播更新时重新抽取 3 条
        self._quote_list = []
        self._refresh_quotes()

    def _refresh_quotes(self):
        """从 quotes.json 随机抽取 3 条名言"""
        quotes_file = os.path.join(data_root(), "quotes.json")
        pool = []
        try:
            with open(quotes_file, "r", encoding="utf-8") as f:
                pool = json.load(f)
        except Exception:
            pass
        
        if not pool or not isinstance(pool, list):
            pool = ["路漫漫其修远兮，吾将上下而求索。"]
            
        if len(pool) >= 3:
            self._quote_list = random.sample(pool, 3)
        else:
            self._quote_list = list(pool)

    # ---------- 播报 ----------
    def _speak(self, text, cue=False, on_done=None, voice=None):
        if not text:
            if on_done:
                try:
                    on_done()
                except Exception:
                    pass
            return
        cfg = read_json('config.json')
        if cue:
            try:
                play_cue()
            except Exception:
                pass

        def _done(_=None):
            self.speaking = False
            if on_done:
                try:
                    on_done()
                except Exception:
                    pass

        self.speaking = True
        try:
            tts.speak(
                text,
                voice=voice or cfg.get('voice', 'zh-CN-XiaoxiaoNeural'),
                rate=cfg.get('tts_rate', '-5%'),
                pitch=cfg.get('tts_pitch', '+0Hz'),
                volume=cfg.get('tts_volume', '+0%'),
                on_done=_done,
            )
        except Exception:
            self.speaking = False

    # ---------- 主题 ----------
    def _apply_theme(self, now):
        cfg = read_json('config.json')
        bright = bool(cfg.get('bar_bright', True))
        day = bright and _is_daytime(now)
        try:
            alpha = float(cfg.get('bar_alpha', 0.55))
        except (TypeError, ValueError):
            alpha = 0.55
        theme = (day, round(alpha, 2))
        if theme == self._last_theme:
            return
        self._last_theme = theme
        fill = BG_DAY_RGB if day else BG_NIGHT_RGB
        fg = TEXT_DAY if day else TEXT_NIGHT
        try:
            self.top.set_style(fill, fg, alpha=alpha)
            self.second.set_style(fill, fg, alpha=max(0.5, alpha - 0.05))
        except Exception:
            pass

    # ---------- 长条2 内容列表 ----------
    def _second_texts(self):
        parts = []
        
        # 1. 名言（加入3条，每次轮播都能看到不同的）
        parts.extend(self._quote_list)

        # 2. 天气（需配置 API Key）
        weather = get_weather_text()
        if weather:
            parts.append(weather)

        # 3. 值日
        parts.append(f'今日值日：{duty.display_text()}')
        
        # 4. 通知
        for n in notices.active_notices():
            t = str(n.get('text', '')).strip()
            if t:
                parts.append(t)
        return parts

    # ---------- 主渲染 ----------
    def _render(self, state_key, now):
        self._apply_theme(now)
        cfg = read_json('config.json')
        school = cfg.get('school_name', '')
        clock = now.strftime('%H:%M:%S')

        if state_key.startswith('class:'):
            p = schedule.current_period(now)
            course = _course_name(p) or '上课'
            teacher = (p or {}).get('teacher', '')
            left = _remain_min(p, now)
            left_s = f'剩{left}分' if left is not None else ''
            suffix = f' · {left_s}'
            self.top.show_corner(course, teacher=teacher, suffix=suffix)

        elif state_key.startswith('selfstudy:'):
            p = schedule.current_period(now)
            teacher = (p or {}).get('teacher', '')
            left = _remain_min(p, now)
            left_s = f'剩{left}分' if left is not None else ''
            end_s = f'{p["end"]}结束' if p else ''
            suffix = f' · {left_s} · {end_s} · {clock}'
            self.top.show_main('自习', teacher=teacher, suffix=suffix)

        elif state_key == 'break':
            nxt = schedule.next_period(now)
            mins = schedule.minutes_to_next(now)
            if nxt and mins is not None:
                course = _course_name(nxt)
                teacher = nxt.get('teacher', '')
                self.top.show_main(f'课间 · 后上{course}', teacher=teacher, suffix=f' · {mins}分 · {clock}')
            else:
                self.top.show_main('课间休息', suffix=f' · {clock}')

        else:
            nxt = schedule.next_period(now)
            head = f'{school} ' if school else ''
            if nxt:
                course = _course_name(nxt)
                teacher = nxt.get('teacher', '')
                self.top.show_main(f'{head}下节课 {course}', teacher=teacher, suffix=f' {nxt["start"]} · {clock}')
            else:
                self.top.show_main(f'{head}今日课程结束', suffix=f' · {clock}')

        # 长条2
        if state_key.startswith('class:'):
            self.second.hide()
            self._last_second_texts = []
        elif self.speaking:
            self.second.show_list([f'今日值日：{duty.display_text()}'], dwell_seconds=SECOND_BAR_DWELL)
            self._last_second_texts = []
        else:
            texts = self._second_texts()
            # 如果列表内容（非名言部分）发生变化，或者刚刚开始显示，则重新抽取名言
            if texts != self._last_second_texts:
                # 判断是否是因为除了名言之外的元素变化导致的更新
                # 简单起见，直接在每次刷新列表时重新抽取名言
                self._refresh_quotes()
                # 重新生成列表
                texts = self._second_texts()
                self._last_second_texts = texts
                self.second.show_list(texts, dwell_seconds=SECOND_BAR_DWELL)

    # ---------- 主循环 ----------
    def _tick(self):
        now = datetime.datetime.now()
        try:
            self._drain_queue()
            if self.temp_until:
                if now < self.temp_until:
                    self.root.after(TICK_MS, self._tick)
                    return
                self.temp_until = None

            key = schedule.state_key(now)
            self._on_state_change(key)
            self.last_state = key

            self._render(key, now)
            self._duty_broadcast(now)
            self._pre_class_hint(now)
            self._notice_broadcast(now, key)
        except Exception:
            pass
        self.root.after(TICK_MS, self._tick)

    def _drain_queue(self):
        while not gui_queue.empty():
            try:
                msg = gui_queue.get_nowait()
            except Exception:
                break
            if msg.get('type') == 'dev_msg' and msg.get('text'):
                secs = max(3, min(int(msg.get('seconds', 10)), 3600))
                self.top.show_main(msg['text'])
                self.temp_until = datetime.datetime.now() + datetime.timedelta(seconds=secs)
                if msg.get('speak'):
                    self._speak(msg['text'])

    def _on_state_change(self, key):
        """状态切换时（上下课）：只响提示音，不进行语音播报。"""
        if not self.last_state or self.last_state == key:
            return
        prev, cur = self.last_state, key
        cfg = read_json('config.json')
        if not cfg.get('broadcast_next', True):
            return

        if cur == 'break' and prev.startswith('class:'):
            try:
                play_cue()
            except Exception:
                pass
        elif cur.startswith('class:') and not prev.startswith('class:'):
            try:
                play_cue()
            except Exception:
                pass

    def _pre_class_hint(self, now):
        """课前 N 分钟提醒：仅响提示音。"""
        cfg = read_json('config.json')
        if not cfg.get('broadcast_next', True):
            return
        pre = int(cfg.get('pre_minutes', 3) or 3)
        if pre <= 0:
            return
        nxt = schedule.next_period(now)
        if not nxt:
            return
        mins = schedule.minutes_to_next(now)
        if mins is None or not (0 < mins <= pre):
            return
        tag = f'{now.date().isoformat()}:{nxt.get("no")}'
        if tag in self.notified_pre:
            return
        self.notified_pre.add(tag)
        
        try:
            play_cue()
        except Exception:
            pass

    def _duty_broadcast(self, now):
        cfg = read_json('config.json')
        if not cfg.get('broadcast_duty', True):
            return
        target = cfg.get('duty_bell', '06:45')
        today = now.date().isoformat()
        if self.duty_bcast_date == today:
            return
        try:
            h, m = map(int, target.split(':'))
        except (ValueError, AttributeError):
            return
        if now.hour == h and now.minute >= m:
            self.duty_bcast_date = today
            template = cfg.get('duty_template', '请 {dorm} 寝室的同学今天值日')
            text = template.replace('{dorm}', duty.display_text())
            self._speak(text, cue=True)

    def _notice_broadcast(self, now, state_key):
        in_class = state_key.startswith('class:')
        cfg = read_json('config.json')
        urgent_voice = cfg.get('urgent_voice') or cfg.get('voice', 'zh-CN-XiaoxiaoNeural')

        for n in notices.active_notices():
            level = n.get('level', 'normal')
            if in_class and level != 'urgent':
                continue

            played = int(n.get('played', 0) or 0)
            repeat = max(1, int(n.get('repeat', 1) or 1))

            if level in ('strong', 'urgent') and not n.get('banner_shown'):
                try:
                    if level == 'urgent':
                        self.banner.popup(n['text'], seconds=8, level='urgent')
                    else:
                        self.toast.popup(n['text'], level='strong', seconds=6)
                except Exception:
                    pass
                notices.mark_banner_shown(n['id'])
                return

            if level == 'urgent' and played < repeat:
                if not self.speaking:
                    self._speak(n['text'], cue=True, voice=urgent_voice)
                    notices.mark_played(n['id'])
                    return

    # ---------- 设置 ----------
    def open_settings(self):
        from gui.settings import SettingsWindow
        if self.settings_win is not None:
            try:
                self.settings_win.lift()
                self.settings_win.focus_force()
                return
            except tk.TclError:
                pass
        self.settings_win = SettingsWindow(self.root, speak=self._speak)

    def run(self):
        now = datetime.datetime.now()
        self._render(schedule.state_key(now), now)
        self.last_state = schedule.state_key(now)
        self.root.after(TICK_MS, self._tick)
        self.root.mainloop()


def main():
    ClassroomApp().run()


if __name__ == "__main__":
    main()