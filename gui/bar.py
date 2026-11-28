# gui/bar.py
import ctypes
import tkinter as tk
import tkinter.font as tkfont

from PIL import Image, ImageDraw, ImageTk
from core.jsonstore import read_json, update_json

FONT_MAIN = ('Microsoft YaHei UI', 20, 'bold')
FONT_TEACHER = ('Microsoft YaHei UI', 13)
FONT_SUB = ('Microsoft YaHei UI', 14, 'bold')
FONT_TOAST = ('Microsoft YaHei UI', 17, 'bold')
FONT_BANNER = ('Microsoft YaHei UI', 22, 'bold')

COLOR_KEY_RGB = (255, 0, 255)
COLOR_KEY_HEX = '#ff00ff'

BG_DAY_RGB = (248, 248, 252)
BG_NIGHT_RGB = (22, 22, 28)
TEXT_DAY = '#1a1a20'
TEXT_NIGHT = '#f5f5fa'

TOAST_COLORS = {
    'strong': (212, 145, 45),
    'info': (56, 96, 178),
    'urgent': (168, 40, 40),
}

_GWL_EXSTYLE = -20
_WS_EX_LAYERED = 0x00080000
_LWA_ALPHA = 0x2
_LWA_COLORKEY = 0x1
_GA_ROOT = 2


def _root_hwnd(widget):
    user32 = ctypes.windll.user32
    user32.GetAncestor.restype = ctypes.c_void_p
    user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    hwnd = widget.winfo_id()
    root = user32.GetAncestor(ctypes.c_void_p(hwnd), _GA_ROOT)
    return root or hwnd


def _set_layered(widget, alpha, color_key_rgb=COLOR_KEY_RGB):
    try:
        user32 = ctypes.windll.user32
        hwnd = _root_hwnd(widget)
        style = user32.GetWindowLongW(ctypes.c_void_p(hwnd), _GWL_EXSTYLE)
        user32.SetWindowLongW(ctypes.c_void_p(hwnd), _GWL_EXSTYLE,
                              style | _WS_EX_LAYERED)
        r, g, b = color_key_rgb
        colorref = (b << 16) | (g << 8) | r
        a = max(0, min(255, int(round(alpha * 255))))
        user32.SetLayeredWindowAttributes(
            ctypes.c_void_p(hwnd), colorref, a, _LWA_ALPHA | _LWA_COLORKEY)
        return True
    except Exception:
        return False


def _make_rounded_bg(w, h, radius, fill_rgb):
    scale = 4
    W, H = max(1, w * scale), max(1, h * scale)
    img = Image.new('RGB', (W, H), COLOR_KEY_RGB)
    ImageDraw.Draw(img).rounded_rectangle(
        [0, 0, W - 1, H - 1], radius=radius * scale, fill=fill_rgb
    )
    return img.resize((w, h), Image.LANCZOS)


class _BaseBar:
    def __init__(self, root, height=64, y=14, alpha=0.55, font=FONT_MAIN, on_open_settings=None):
        self.root = root
        self.h = height
        self.y = y
        self.font = font
        self.alpha = alpha
        self.fill_rgb = BG_NIGHT_RGB
        self.text_color = TEXT_NIGHT
        self.radius = 22
        self._on_open_settings = on_open_settings

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes('-topmost', True)
        self.win.configure(bg=COLOR_KEY_HEX)
        self.win.update_idletasks()
        _set_layered(self.win, alpha)

        self.canvas = tk.Canvas(self.win, bg=COLOR_KEY_HEX,
                                highlightthickness=0, bd=0)
        self.canvas.pack(fill='both', expand=True)
        
        self.canvas.bind('<Double-Button-1>', self._on_dbl_click)

        self._img_ref = None
        self._text_id = self.canvas.create_text(
            24, 0, fill=self.text_color, font=self.font, anchor='w')
        self._geometry = None
        self._anim_job = None
        self._visible = False
        self._mode = None

        self._slide_job = None
        self._texts = []
        self._text_idx = 0
        self._slide_text_id = None

        self.win.withdraw()

    def _on_dbl_click(self, event):
        if self._on_open_settings:
            self._on_open_settings()

    # ---- 样式 ----
    def set_style(self, fill_rgb, text_color, alpha=None, radius=None):
        changed = (fill_rgb != self.fill_rgb or text_color != self.text_color)
        self.fill_rgb = fill_rgb
        self.text_color = text_color
        self.canvas.itemconfig(self._text_id, fill=text_color)
        if self._slide_text_id:
            self.canvas.itemconfig(self._slide_text_id, fill=text_color)
        if alpha is not None and abs(alpha - self.alpha) > 0.001:
            self.alpha = alpha
            _set_layered(self.win, alpha)
            changed = True
        if radius is not None and radius != self.radius:
            self.radius = radius
            changed = True
        if changed and self._geometry:
            x, y, w, h = self._geometry
            self._apply(x, y, w, h)

    # ---- 几何 ----
    def _apply(self, x, y, w, h):
        w, h = max(1, int(w)), max(1, int(h))
        self.win.geometry(f'{w}x{h}+{x}+{y}')
        self.canvas.config(width=w, height=h)

        bg = _make_rounded_bg(w, h, min(self.radius, h // 2), self.fill_rgb)
        self._img_ref = ImageTk.PhotoImage(bg)
        self.canvas.delete('bgimg')
        self.canvas.create_image(0, 0, anchor='nw', image=self._img_ref, tags='bgimg')
        self.canvas.tag_lower('bgimg')

        if self._mode == 'banner':
            self.canvas.coords(self._text_id, w // 2, h // 2)
        elif not self._slide_job:
            self.canvas.coords(self._text_id, 24, h // 2)
        self._geometry = (x, y, w, h)

    def _measure_text(self, text, font=None):
        f = font or self.font
        tkf = tkfont.Font(family=f[0], size=f[1], weight=f[2] if len(f) > 2 else 'normal')
        return tkf.measure(text)

    # ---- 动画 ----
    def _animate_to(self, x, y, w, h, text):
        self.canvas.itemconfig(self._text_id, text=text)
        if self._anim_job:
            try:
                self.win.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None
        start = self._geometry or (x, y, w, h)
        steps = 12
        state = {'i': 0}

        def _step():
            state['i'] += 1
            t = state['i'] / steps
            cx = int(start[0] + (x - start[0]) * t)
            cy = int(start[1] + (y - start[1]) * t)
            cw = int(start[2] + (w - start[2]) * t)
            ch = int(start[3] + (h - start[3]) * t)
            self._apply(cx, cy, cw, ch)
            if state['i'] < steps:
                self._anim_job = self.win.after(18, _step)
            else:
                self._anim_job = None

        _step()

    # ---- 显隐 ----
    def show(self):
        if not self._visible:
            self.win.deiconify()
            self._visible = True

    def hide(self):
        if self._visible:
            if self._anim_job:
                try:
                    self.win.after_cancel(self._anim_job)
                except Exception:
                    pass
                self._anim_job = None
            self._stop_slide()
            self.win.withdraw()
            self._visible = False
            self._geometry = None

    def _stop_slide(self):
        if self._slide_job:
            try:
                self.win.after_cancel(self._slide_job)
            except Exception:
                pass
            self._slide_job = None
        if self._slide_text_id:
            self.canvas.delete(self._slide_text_id)
            self._slide_text_id = None


class TopBar(_BaseBar):
    def __init__(self, root, on_open_settings=None):
        super().__init__(root, height=66, y=14, alpha=0.6, font=FONT_MAIN, on_open_settings=on_open_settings)
        self._teacher_id = None
        self._suffix_id = None
        self._last_key = None
        self._tk_font_main = tkfont.Font(family="Microsoft YaHei UI", size=20, weight="bold")
        self._tk_font_teacher = tkfont.Font(family="Microsoft YaHei UI", size=13)
        
        cfg = read_json('config.json')
        self.corner_side = cfg.get('bar_corner_side', 'right')
        
        self._is_dragging = False
        self._cur_text = ''
        self._cur_teacher = ''
        self._cur_suffix = ''
        
        # 绑定鼠标拖动事件
        self.canvas.bind('<ButtonPress-1>', self._on_press)
        self.canvas.bind('<B1-Motion>', self._on_drag)
        self.canvas.bind('<ButtonRelease-1>', self._on_release)

    def _measure_main(self, text):
        return self._tk_font_main.measure(text)

    def _measure_teacher(self, teacher):
        return self._tk_font_teacher.measure(f'（{teacher}）') if teacher else 0

    def _apply_layout(self, x, y, w, h, text, teacher, suffix, main_w, teacher_w, animate=True):
        self.canvas.itemconfig(self._text_id, text=text, font=FONT_MAIN, anchor='w', fill=self.text_color)
        self.canvas.coords(self._text_id, 24, h // 2)

        if teacher:
            if not self._teacher_id:
                self._teacher_id = self.canvas.create_text(0, 0, font=FONT_TEACHER, fill=self.text_color, anchor='w')
            self.canvas.itemconfig(self._teacher_id, text=f'（{teacher}）', fill=self.text_color)
            self.canvas.coords(self._teacher_id, 24 + main_w, h // 2 + 2)
        elif self._teacher_id:
            self.canvas.delete(self._teacher_id)
            self._teacher_id = None

        if not self._suffix_id:
            self._suffix_id = self.canvas.create_text(0, 0, font=FONT_MAIN, fill=self.text_color, anchor='w')
        self.canvas.itemconfig(self._suffix_id, text=suffix, fill=self.text_color)
        self.canvas.coords(self._suffix_id, 24 + main_w + teacher_w, h // 2)

        if animate and self._geometry and self._geometry[2:] != (w, h):
            self._animate_to(x, y, w, h, text)
        else:
            self._apply(x, y, w, h)

    def _update_text_only(self, text, teacher, suffix):
        main_w = self._measure_main(text)
        teacher_w = self._measure_teacher(teacher)
        self.canvas.itemconfig(self._text_id, text=text, fill=self.text_color)
        
        if teacher:
            if not self._teacher_id:
                self._teacher_id = self.canvas.create_text(0, 0, font=FONT_TEACHER, fill=self.text_color, anchor='w')
            self.canvas.itemconfig(self._teacher_id, text=f'（{teacher}）', fill=self.text_color)
            self.canvas.coords(self._teacher_id, 24 + main_w, self.h // 2 + 2)
        elif self._teacher_id:
            self.canvas.delete(self._teacher_id)
            self._teacher_id = None
            
        if not self._suffix_id:
            self._suffix_id = self.canvas.create_text(0, 0, font=FONT_MAIN, fill=self.text_color, anchor='w')
        self.canvas.itemconfig(self._suffix_id, text=suffix, fill=self.text_color)
        self.canvas.coords(self._suffix_id, 24 + main_w + teacher_w, self.h // 2)

    def show_main(self, text, teacher='', suffix=''):
        self.show()
        self._mode = 'main'
        self._stop_slide()
        sw = self.win.winfo_screenwidth()
        
        main_w = self._measure_main(text)
        teacher_w = self._measure_teacher(teacher)
        key = (text, teacher)

        if key != self._last_key:
            self._last_key = key
            max_suffix_w = self._measure_main(' · 剩99分 · 23:59下课 · 23:59:59')
            total_tw = main_w + teacher_w + max_suffix_w
            w = min(max(total_tw + 96, 560), sw - 40)
            h = self.h
            x = (sw - w) // 2
            y = self.y
            self._apply_layout(x, y, w, h, text, teacher, suffix, main_w, teacher_w)
        else:
            if self._suffix_id:
                self.canvas.itemconfig(self._suffix_id, text=suffix, fill=self.text_color)

    def show_corner(self, text, teacher='', suffix=''):
        self._cur_text = text
        self._cur_teacher = teacher
        self._cur_suffix = suffix

        if self._is_dragging:
            self._update_text_only(text, teacher, suffix)
            return

        self.show()
        self._mode = 'corner'
        self._stop_slide()
        sw = self.win.winfo_screenwidth()
        
        main_w = self._measure_main(text)
        teacher_w = self._measure_teacher(teacher)
        key = (text, teacher)

        if key != self._last_key:
            self._last_key = key
            max_suffix_w = self._measure_main(' · 剩99分')
            total_tw = main_w + teacher_w + max_suffix_w
            w = min(max(total_tw + 96, 300), sw - 40)
            h = 66
            
            # 根据 corner_side 计算 x
            x = 24 if self.corner_side == 'left' else (sw - w - 24)
            y = 22
            self._apply_layout(x, y, w, h, text, teacher, suffix, main_w, teacher_w)
        else:
            if self._suffix_id:
                self.canvas.itemconfig(self._suffix_id, text=suffix, fill=self.text_color)

    def _on_press(self, event):
        if self._mode != 'corner':
            return
        self._drag_start_x = event.x_root
        self._drag_start_y = event.y_root
        self._drag_win_x = self.win.winfo_x()
        self._drag_win_y = self.win.winfo_y()
        self._is_dragging = True
        
        # 取消当前的动画以避免冲突
        if self._anim_job:
            try:
                self.win.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None

    def _on_drag(self, event):
        if not getattr(self, '_is_dragging', False):
            return
        dx = event.x_root - self._drag_start_x
        dy = event.y_root - self._drag_start_y
        new_x = self._drag_win_x + dx
        new_y = self._drag_win_y + dy
        self.win.geometry(f'+{new_x}+{new_y}')
        if self._geometry:
            _, _, w, h = self._geometry
            self._geometry = (new_x, new_y, w, h)

    def _on_release(self, event):
        if not getattr(self, '_is_dragging', False):
            return
        self._is_dragging = False
        sw = self.win.winfo_screenwidth()
        cx = self.win.winfo_x() + self.win.winfo_width() / 2
        
        # 判断吸附到哪一边
        new_side = 'left' if cx < sw / 2 else 'right'
        if new_side != self.corner_side:
            self.corner_side = new_side
            try:
                update_json('config.json', {'bar_corner_side': self.corner_side})
            except Exception:
                pass
                
        # 触发吸附动画
        self.show_corner(self._cur_text, teacher=self._cur_teacher, suffix=self._cur_suffix)


class SecondBar(_BaseBar):
    def __init__(self, root, on_open_settings=None):
        super().__init__(root, height=46, y=92, alpha=0.55, font=FONT_SUB, on_open_settings=on_open_settings)
        self.radius = 18
        self._dwell_ms = 6000

    def show_list(self, texts, dwell_seconds=6):
        if not texts:
            self.hide()
            return
        self.show()
        self._stop_slide()
        self._texts = list(texts)
        self._text_idx = 0
        self._dwell_ms = int(dwell_seconds * 1000)
        self._render_current()

    def _render_current(self):
        sw = self.win.winfo_screenwidth()
        text = self._texts[self._text_idx]
        tw = self._measure_text(text, FONT_SUB)
        w = min(max(tw + 72, 380), int(sw * 0.72))
        h = self.h
        x = (sw - w) // 2

        self.canvas.itemconfig(self._text_id, text=text, font=FONT_SUB, anchor='w')
        self.canvas.coords(self._text_id, 24, h // 2)
        self._apply(x, self.y, w, h)

        self._slide_job = self.win.after(self._dwell_ms, self._slide_to_next)

    def _slide_to_next(self):
        if not self._texts or len(self._texts) <= 1:
            self._slide_job = self.win.after(self._dwell_ms, self._slide_to_next)
            return

        h = self.h
        next_idx = (self._text_idx + 1) % len(self._texts)
        next_text = self._texts[next_idx]

        cur_id = self._text_id
        self.canvas.coords(cur_id, 24, h // 2)

        self._slide_text_id = self.canvas.create_text(
            24, h + h // 2, text=next_text, font=FONT_SUB,
            fill=self.text_color, anchor='w', tags='slide_next')

        steps = 10
        state = {'i': 0}

        def _step():
            state['i'] += 1
            t = state['i'] / steps
            self.canvas.coords(cur_id, 24, h // 2 - int(h * t))
            self.canvas.coords(self._slide_text_id, 24, h + h // 2 - int(h * t))
            if state['i'] < steps:
                self._slide_job = self.win.after(25, _step)
            else:
                self.canvas.delete(self._slide_text_id)
                self._slide_text_id = None
                self.canvas.itemconfig(cur_id, text=next_text)
                self.canvas.coords(cur_id, 24, h // 2)
                self._text_idx = next_idx
                self._slide_job = self.win.after(self._dwell_ms, self._slide_to_next)

        _step()


class Toast(tk.Toplevel):
    def __init__(self, root):
        super().__init__(root)
        self.overrideredirect(True)
        self.attributes('-topmost', True)
        self.configure(bg=COLOR_KEY_HEX)
        self.update_idletasks()
        _set_layered(self, 0.0)
        self.canvas = tk.Canvas(self, bg=COLOR_KEY_HEX,
                                highlightthickness=0, bd=0)
        self.canvas.pack(fill='both', expand=True)
        self._img = None
        self._hide_job = None
        self.withdraw()

    def popup(self, text, level='strong', seconds=6):
        self.deiconify()
        w, h = 540, 105
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = (sw - w) // 2
        y = int(sh * 0.22)
        self.geometry(f'{w}x{h}+{x}+{y}')
        self.canvas.config(width=w, height=h)

        fill = TOAST_COLORS.get(level, TOAST_COLORS['strong'])
        bg = _make_rounded_bg(w, h, 24, fill)
        self._img = ImageTk.PhotoImage(bg)
        self.canvas.delete('all')
        self.canvas.create_image(0, 0, anchor='nw', image=self._img)
        self.canvas.create_text(
            w // 2, h // 2, text=text, fill='#ffffff',
            font=FONT_TOAST, width=w - 60, justify='center', anchor='center',
        )

        self._fade(0.0, 0.92, 250)
        if self._hide_job:
            try:
                self.after_cancel(self._hide_job)
            except Exception:
                pass
        self._hide_job = self.after(
            int(seconds * 1000),
            lambda: self._fade(0.92, 0.0, 250, self.withdraw))

    def _fade(self, a0, a1, duration_ms, on_done=None):
        steps = 15
        def _step(i):
            if i > steps:
                if on_done:
                    on_done()
                return
            a = a0 + (a1 - a0) * i / steps
            _set_layered(self, a)
            self.after(max(1, int(duration_ms / steps)),
                       lambda: _step(i + 1))
        _step(0)


class NoticeBanner(_BaseBar):
    def __init__(self, root):
        super().__init__(root, height=150, y=0, alpha=0.88, font=FONT_BANNER)
        self.radius = 28
        self._hide_job = None
        self._mode = 'banner'

    def popup(self, text, seconds=8, level='urgent'):
        self.show()
        self._mode = 'banner'
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        w = min(820, sw - 80)
        h = 150
        x = (sw - w) // 2
        y = int(sh * 0.28)
        fill = TOAST_COLORS.get(level, TOAST_COLORS['urgent'])
        self.set_style(fill, '#ffffff')
        self.canvas.itemconfig(
            self._text_id, text=text, width=w - 100,
            justify='center', anchor='center')
        self._apply(x, y, w, h)
        if self._hide_job:
            try:
                self.win.after_cancel(self._hide_job)
            except Exception:
                pass
        self._hide_job = self.win.after(int(seconds * 1000), self.hide)