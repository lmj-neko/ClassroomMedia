# gui/settings.py — tkinter 普通设置窗口（音色 + 开发者信息，无权限编辑公告）
import tkinter as tk
import tkinter.scrolledtext as st
from tkinter import ttk, messagebox
import webbrowser

from core import tts
from core.jsonstore import read_json, update_json

# ==========================================
# 开发者信息（在此处自由编辑，支持换行）
# ==========================================
DEVELOPER_INFO = """
ClassroomMedia 教室多媒体值守系统
版本：v1.6.7

【开发者信息】
<->lmj独立设计开发
版权归属@JY_Information_Technology_Joint_Studio [Chief Knowledge Officer] kai/lmj 
<->联系我们:
    [JY信息开源协作平台(JYITJS官方网站)] https://www.jyit.is-a.dev/
    [工作室邮箱] jyitjs@jyit.is-a.dev
    [私人工作] lmj@jyit.is-a.dev
    [私人邮箱] lmj.ys@outlook.com
——"看到我们的工作室了嘛？或者就这个程序呢？"
——"怎么样？厉害吧~"
——"才不是为了你们才写的这个程序呢..."

【功能说明】
- 提供教室作息提醒、值日提醒与通知展示功能。
- 支持通过 Web 控制台远程管理课表、通知等。
- TTS 语音播报支持多音色切换。

【使用说明】
双击屏幕顶部的长条，即可随时打开此设置窗口。
"""
# ==========================================

VOICES = [
    ('晓晓（女·温柔）', 'zh-CN-XiaoxiaoNeural'),
    ('云希（男·阳光）', 'zh-CN-YunxiNeural'),
    ('云健（男·磁性）', 'zh-CN-YunjianNeural'),
    ('晓伊（女·稚嫩）', 'zh-CN-XiaoyiNeural'),
    ('云扬（男·新闻）', 'zh-CN-YunyangNeural'),
    ('云龙（男·活泼）', 'zh-CN-YunlongNeural'),
]


class SettingsWindow(tk.Toplevel):
    def __init__(self, root, speak=None):
        super().__init__(root)
        self.title('ClassroomMedia 设置')
        self.geometry('520x650')
        self.attributes('-topmost', True)
        self.resizable(False, False)
        self._speak = speak
        cfg = read_json('config.json')

        pad = {'padx': 14, 'pady': 6}
        frm = ttk.Frame(self)
        frm.pack(fill='both', expand=True, padx=8, pady=8)
        frm.columnconfigure(1, weight=1)

        # 播报音色
        ttk.Label(frm, text='播报音色').grid(row=0, column=0, sticky='w', **pad)
        self.voice_cb = ttk.Combobox(frm, width=24, state='readonly',
                                     values=[v[0] for v in VOICES])
        cur = cfg.get('voice', '')
        names = [v[1] for v in VOICES]
        self.voice_cb.current(names.index(cur) if cur in names else 0)
        self.voice_cb.grid(row=0, column=1, columnspan=2, sticky='w', **pad)
        self.online_btn = ttk.Button(frm, text='联网获取更多音色', command=self._load_online)
        self.online_btn.grid(row=0, column=3, sticky='w', **pad)

        # 语速
        ttk.Label(frm, text='语速').grid(row=1, column=0, sticky='w', **pad)
        self.rate_cb = ttk.Combobox(frm, width=10, state='readonly',
                                    values=['-25%', '-10%', '-5%', '+0%', '+10%', '+25%'])
        v = cfg.get('tts_rate', '-5%')
        rate_opts = ['-25%', '-10%', '-5%', '+0%', '+10%', '+25%']
        self.rate_cb.current(rate_opts.index(v) if v in rate_opts else 2)
        self.rate_cb.grid(row=1, column=1, sticky='w', **pad)
        self.test_btn = ttk.Button(frm, text='试听', command=self._test)
        self.test_btn.grid(row=1, column=2, columnspan=2, sticky='w', **pad)

        # 提示音模式
        ttk.Label(frm, text='提示音').grid(row=2, column=0, sticky='w', **pad)
        self.cue_var = tk.StringVar(value=cfg.get('cue_mode', 'wav'))
        for i, (txt, val) in enumerate([('WAV 文件', 'wav'), ('蜂鸣 Beep', 'beep'), ('系统铃声 \\a', 'bell')]):
            ttk.Radiobutton(frm, text=txt, value=val, variable=self.cue_var)\
                .grid(row=2, column=1 + i, sticky='w', **pad)

        # 开关
        self.sw_next = tk.BooleanVar(value=bool(cfg.get('broadcast_next', True)))
        self.sw_duty = tk.BooleanVar(value=bool(cfg.get('broadcast_duty', True)))
        ttk.Checkbutton(frm, text='上下课自动播报', variable=self.sw_next)\
            .grid(row=3, column=0, columnspan=2, sticky='w', **pad)
        ttk.Checkbutton(frm, text='每日值日播报', variable=self.sw_duty)\
            .grid(row=3, column=2, columnspan=2, sticky='w', **pad)

        # 值日播报时间
        ttk.Label(frm, text='值日播报时间').grid(row=4, column=0, sticky='w', **pad)
        self.bell_ent = ttk.Entry(frm, width=10)
        self.bell_ent.insert(0, cfg.get('duty_bell', '06:45'))
        self.bell_ent.grid(row=4, column=1, sticky='w', **pad)

        # 学校/班级名
        ttk.Label(frm, text='班级名称').grid(row=5, column=0, sticky='w', **pad)
        self.name_ent = ttk.Entry(frm, width=24)
        self.name_ent.insert(0, cfg.get('school_name', ''))
        self.name_ent.grid(row=5, column=1, columnspan=3, sticky='w', **pad)

        # 按钮栏
        btn_frame = ttk.Frame(frm)
        btn_frame.grid(row=6, column=0, columnspan=4, sticky='w', pady=(10, 16), padx=14)
        
        ttk.Button(btn_frame, text='保存设置', command=self._save).pack(side='left', padx=(0, 16))
        ttk.Button(btn_frame, text='打开 Web 控制台', command=self._open_console).pack(side='left')

        # ================= 开发者信息区 =================
        ttk.Separator(frm, orient='horizontal').grid(row=7, column=0, columnspan=4, sticky='ew', padx=14, pady=(4, 8))
        ttk.Label(frm, text='关于 / 开发者信息', font=('Microsoft YaHei', 10, 'bold'))\
            .grid(row=8, column=0, columnspan=4, sticky='w', padx=14)
        
        dev_box = st.ScrolledText(frm, height=12, width=60, font=('Microsoft YaHei', 10),
                                  bg='#f8f9fa', wrap='word', borderwidth=1, relief='solid')
        dev_box.insert('1.0', DEVELOPER_INFO.strip())
        dev_box.config(state='disabled')
        dev_box.grid(row=9, column=0, columnspan=4, padx=14, pady=(4, 10), sticky='nsew')
        
        frm.rowconfigure(9, weight=1)

        self._online_voices = []

    def _load_online(self):
        self.online_btn.config(state='disabled', text='获取中…')

        def _cb(voices):
            def _ui():
                self.online_btn.config(state='normal', text='联网获取更多音色')
                zh = [v for v in (voices or []) if v.get('Locale', '').startswith('zh')]
                if not zh:
                    messagebox.showwarning('提示', '未获取到中文音色，需联网且安装 edge-tts', parent=self)
                    return
                self._online_voices = zh
                names = [f"{v['FriendlyName'].replace('Microsoft Podcast', '')} ({v['ShortName']})"
                         for v in zh]
                self.voice_cb['values'] = [v[0] for v in VOICES] + names
                self.voice_cb.current(0)
            self.after(0, _ui)

        tts.list_voices_async(_cb)

    def _voice_id(self):
        idx = self.voice_cb.current()
        if idx < len(VOICES):
            return VOICES[idx][1]
        real = self.voice_cb['values'][idx]
        return real.split('(')[-1].rstrip(')')

    def _test(self):
        if self._speak:
            self._speak('同学们好，这是试听效果。')
        else:
            tts.speak('同学们好，这是试听效果。', self._voice_id())

    def _open_console(self):
        cfg = read_json('config.json')
        port = cfg.get('web_port', 8000)
        url = f"http://127.0.0.1:{port}/login"
        try:
            webbrowser.open(url)
        except Exception as e:
            messagebox.showerror('错误', f'无法打开浏览器：{e}', parent=self)

    def _save(self):
        update_json('config.json', {
            'voice': self._voice_id(),
            'tts_rate': self.rate_cb.get(),
            'cue_mode': self.cue_var.get(),
            'broadcast_next': self.sw_next.get(),
            'broadcast_duty': self.sw_duty.get(),
            'duty_bell': self.bell_ent.get().strip() or '06:45',
            'school_name': self.name_ent.get().strip(),
        })
        messagebox.showinfo('已保存', '设置已写入 config.json', parent=self)