import tkinter as tk
from tkinter import ttk, messagebox, font
import time
import winsound
import json
from pathlib import Path


CONFIG_FILE = Path.home() / ".pomodoro_config.json"

DEFAULT_CONFIG = {
    "work_minutes": 25,
    "short_break_minutes": 5,
    "long_break_minutes": 15,
    "pomodoros_before_long_break": 4,
    "sound_enabled": True,
    "always_on_top": False,
    "auto_start_break": False,
    "auto_start_work": False,
    "theme": "default",
}

THEMES = {
    "default": {
        "bg": "#2B2B2B",
        "fg": "#FFFFFF",
        "accent": "#E74C3C",
        "accent_light": "#FF6B6B",
        "card_bg": "#363636",
        "btn_bg": "#404040",
        "btn_fg": "#FFFFFF",
        "btn_hover": "#505050",
        "break_accent": "#2ECC71",
        "break_accent_light": "#6DDBA0",
        "label_fg": "#AAAAAA",
        "progress_bg": "#404040",
    },
    "light": {
        "bg": "#F5F5F5",
        "fg": "#2C3E50",
        "accent": "#E74C3C",
        "accent_light": "#FF6B6B",
        "card_bg": "#FFFFFF",
        "btn_bg": "#E0E0E0",
        "btn_fg": "#2C3E50",
        "btn_hover": "#D0D0D0",
        "break_accent": "#27AE60",
        "break_accent_light": "#6DDBA0",
        "label_fg": "#7F8C8D",
        "progress_bg": "#E0E0E0",
    },
    "nord": {
        "bg": "#2E3440",
        "fg": "#ECEFF4",
        "accent": "#BF616A",
        "accent_light": "#D08770",
        "card_bg": "#3B4252",
        "btn_bg": "#434C5E",
        "btn_fg": "#ECEFF4",
        "btn_hover": "#4C566A",
        "break_accent": "#A3BE8C",
        "break_accent_light": "#B0CE9A",
        "label_fg": "#81A1C1",
        "progress_bg": "#434C5E",
    },
    "dracula": {
        "bg": "#282A36",
        "fg": "#F8F8F2",
        "accent": "#FF5555",
        "accent_light": "#FF6E6E",
        "card_bg": "#44475A",
        "btn_bg": "#6272A4",
        "btn_fg": "#F8F8F2",
        "btn_hover": "#7082B8",
        "break_accent": "#50FA7B",
        "break_accent_light": "#7BFF9E",
        "label_fg": "#BD93F9",
        "progress_bg": "#44475A",
    },
}


def load_config():
    if CONFIG_FILE.exists():
        try:
            cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            merged = DEFAULT_CONFIG.copy()
            merged.update(cfg)
            return merged
        except (json.JSONDecodeError, OSError):
            pass
    return DEFAULT_CONFIG.copy()


def save_config(config):
    try:
        CONFIG_FILE.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


class PomodoroTimer:
    MODE_WORK = "work"
    MODE_SHORT_BREAK = "short_break"
    MODE_LONG_BREAK = "long_break"

    def __init__(self, root):
        self.root = root
        self.root.title("番茄钟 - Pomodoro Timer")
        self.root.minsize(420, 520)

        self.config = load_config()
        self.theme = THEMES.get(self.config.get("theme", "default"), THEMES["default"])

        self.root.configure(bg=self.theme["bg"])
        self.root.option_add("*Background", self.theme["bg"])
        self.root.option_add("*Foreground", self.theme["fg"])
        self._init_fonts()

        if self.config["always_on_top"]:
            self.root.attributes("-topmost", True)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Timer state
        self.mode = self.MODE_WORK
        self.remaining = self.config["work_minutes"] * 60
        self.is_running = False
        self.is_paused = False
        self.pomodoro_count = 0
        self.completed_sessions = 0
        self.start_time = None
        self.update_id = None

        self._setup_ui()
        self._update_display()
        self.root.bind("<Configure>", self._on_window_resize)

    def _init_fonts(self):
        """Initialize font objects safely across tkinter versions."""
        family = "Microsoft YaHei"
        # Fallback if Microsoft YaHei not available
        try:
            font.nametofont("TkDefaultFont").actual()
            available = [f.lower() for f, *_ in font.families()]
            if family.lower() not in available:
                family = "Segoe UI"
                if family.lower() not in available:
                    family = "TkDefaultFont"
        except Exception:
            family = "TkDefaultFont"

        self.font_sm = font.Font(family=family, size=9)
        self.font_md = font.Font(family=family, size=10)
        self.font_lg = font.Font(family=family, size=11)
        self.font_xl = font.Font(family=family, size=14, weight="bold")
        self.font_xxl = font.Font(family=family, size=56, weight="bold")
        self.font_bold_md = font.Font(family=family, size=11, weight="bold")
        self.font_bold_lg = font.Font(family=family, size=13, weight="bold")
        self.font_underline = font.Font(family=family, size=11, underline=True)

    # ── UI Setup ──────────────────────────────────────────────────

    def _setup_ui(self):
        self.root.geometry("440x580")

        self._main_frame = tk.Frame(self.root, bg=self.theme["bg"])
        self._main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=(20, 20))

        # Title bar
        title_frame = tk.Frame(self._main_frame, bg=self.theme["bg"])
        title_frame.pack(fill=tk.X)

        tk.Label(
            title_frame, text="🍅 番茄钟", font=self.font_xl,
            bg=self.theme["bg"], fg=self.theme["fg"],
        ).pack(side=tk.LEFT)

        # Settings button
        self._settings_btn = self._make_flat_btn(
            title_frame, "⚙", self._open_settings, 18,
            fg=self.theme["label_fg"],
        )
        self._settings_btn.pack(side=tk.RIGHT)

        # Mode tabs
        self._mode_frame = tk.Frame(self._main_frame, bg=self.theme["bg"])
        self._mode_frame.pack(fill=tk.X, pady=(20, 10))

        self._mode_btns = {}
        for mode_id, label in [
            (self.MODE_WORK, "工作"),
            (self.MODE_SHORT_BREAK, "短休息"),
            (self.MODE_LONG_BREAK, "长休息"),
        ]:
            btn = tk.Label(
                self._mode_frame, text=label,
                font=self.font_lg,
                bg=self.theme["bg"],
                cursor="hand2",
            )
            btn.pack(side=tk.LEFT, padx=(0, 20))
            btn.bind("<Button-1>", lambda e, m=mode_id: self._switch_mode(m))
            btn.bind("<Enter>", lambda e, b=btn: b.configure(font=self.font_underline))
            btn.bind("<Leave>", lambda e, b=btn: b.configure(font=self.font_lg))
            self._mode_btns[mode_id] = btn

        # Card background for timer
        self._card = tk.Frame(
            self._main_frame, bg=self.theme["card_bg"],
            highlightbackground=self.theme["progress_bg"],
            highlightthickness=1,
        )
        self._card.pack(fill=tk.BOTH, expand=True, pady=10)
        self._card.pack_propagate(False)

        # Timer display with canvas for circle
        self._canvas_frame = tk.Frame(self._card, bg=self.theme["card_bg"])
        self._canvas_frame.pack(expand=True, fill=tk.BOTH)

        self._canvas_bg = tk.Frame(self._canvas_frame, bg=self.theme["card_bg"])
        self._canvas_bg.pack(expand=True, fill=tk.BOTH)

        self._canvas = tk.Canvas(
            self._canvas_bg, bg=self.theme["card_bg"],
            highlightthickness=0, bd=0,
        )
        self._canvas.pack(expand=True, fill=tk.BOTH, padx=30, pady=(20, 5))

        # Timer text label
        self._time_label = tk.Label(
            self._main_frame, text="25:00",
            font=self.font_xxl,
            bg=self.theme["bg"], fg=self.theme["fg"],
        )
        self._time_label.pack(pady=(5, 0))

        # Mode label under timer
        self._mode_label = tk.Label(
            self._main_frame, text="工作",
            font=self.font_md,
            bg=self.theme["bg"], fg=self.theme["label_fg"],
        )
        self._mode_label.pack()

        # Session count
        self._session_label = tk.Label(
            self._main_frame, text="已完成: 0 个番茄",
            font=self.font_md,
            bg=self.theme["bg"], fg=self.theme["label_fg"],
        )
        self._session_label.pack(pady=(5, 0))

        # Control buttons
        ctrl_frame = tk.Frame(self._main_frame, bg=self.theme["bg"])
        ctrl_frame.pack(pady=(15, 10))

        self._start_btn = self._make_btn(
            ctrl_frame, "开始", self._toggle_start, 120, 40,
            bg=self.theme["accent"], fg="#FFFFFF",
            hover=self.theme["accent_light"],
        )
        self._start_btn.pack(side=tk.LEFT, padx=(0, 10))

        self._reset_btn = self._make_btn(
            ctrl_frame, "重置", self._reset, 90, 40,
            bg=self.theme["btn_bg"], fg=self.theme["btn_fg"],
            hover=self.theme["btn_hover"],
        )
        self._reset_btn.pack(side=tk.LEFT)

        # Status bar
        self._status_bar = tk.Label(
            self._main_frame, text="就绪",
            font=self.font_sm,
            bg=self.theme["bg"], fg=self.theme["label_fg"],
            anchor=tk.W,
        )
        self._status_bar.pack(fill=tk.X, side=tk.BOTTOM, pady=(5, 0))

        # Bind canvas resize
        self._canvas.bind("<Configure>", self._on_canvas_resize)

    def _make_btn(self, parent, text, cmd, width, height, bg, fg, hover):
        btn = tk.Label(
            parent, text=text, font=self.font_bold_md,
            bg=bg, fg=fg, cursor="hand2", width=width // 8,
            height=height // 25,
        )
        btn.bind("<Button-1>", lambda e: cmd())
        btn.bind("<Enter>", lambda e: btn.configure(bg=hover))
        btn.bind("<Leave>", lambda e: btn.configure(bg=bg))
        return btn

    def _make_flat_btn(self, parent, text, cmd, font_size, fg=None):
        btn = tk.Label(
            parent, text=text, font=self.font_md,
            bg=self.theme["bg"], fg=fg or self.theme["fg"],
            cursor="hand2",
        )
        btn.bind("<Button-1>", lambda e: cmd())
        return btn

    # ── Timer Logic ───────────────────────────────────────────────

    def _toggle_start(self):
        if not self.is_running and not self.is_paused:
            self._start()
        elif self.is_running:
            self._pause()
        elif self.is_paused:
            self._resume()

    def _start(self):
        self.is_running = True
        self.is_paused = False
        self.start_time = time.time()
        self._start_btn.configure(text="暂停")
        self._status_bar.configure(text="计时中...")
        self._tick()

    def _pause(self):
        self.is_running = False
        self.is_paused = True
        if self.update_id:
            self.root.after_cancel(self.update_id)
            self.update_id = None
        self._start_btn.configure(text="继续")
        self._status_bar.configure(text="已暂停")

    def _resume(self):
        self.is_running = True
        self.is_paused = False
        self.start_time = time.time() - (self._get_total_seconds() - self.remaining)
        self._start_btn.configure(text="暂停")
        self._status_bar.configure(text="计时中...")
        self._tick()

    def _reset(self):
        self.is_running = False
        self.is_paused = False
        if self.update_id:
            self.root.after_cancel(self.update_id)
            self.update_id = None
        self.remaining = self._get_total_seconds()
        self.start_time = None
        self._start_btn.configure(text="开始")
        self._update_display()
        self._status_bar.configure(text="已重置")

    def _tick(self):
        if not self.is_running:
            return

        elapsed = time.time() - self.start_time
        total = self._get_total_seconds()
        self.remaining = max(0, total - int(elapsed))

        self._update_display()

        if self.remaining <= 0:
            self._on_timer_complete()
            return

        self.update_id = self.root.after(200, self._tick)

    def _on_timer_complete(self):
        self.is_running = False
        self.is_paused = False
        self._start_btn.configure(text="完成!")

        if self.mode == self.MODE_WORK:
            self.pomodoro_count += 1
            self.completed_sessions += 1

        if self.mode == self.MODE_WORK:
            msg = f"工作完成! 已完成 {self.completed_sessions} 个番茄。"
            if self.pomodoro_count % self.config["pomodoros_before_long_break"] == 0:
                msg += "\n该长休息了 (15分钟)"
            else:
                msg += "\n该短休息了 (5分钟)"
        else:
            msg = "休息结束! 准备开始新的番茄。"

        self._show_notification("番茄钟", msg)

        # Auto switch mode
        if self.mode == self.MODE_WORK:
            self._status_bar.configure(text="工作完成!")
            self._auto_start_next_break()
        else:
            self._status_bar.configure(text="休息结束!")
            self.root.after(2000, self._auto_start_next_work)

    def _auto_start_next_break(self):
        if self.pomodoro_count % self.config["pomodoros_before_long_break"] == 0:
            self._switch_mode(self.MODE_LONG_BREAK)
        else:
            self._switch_mode(self.MODE_SHORT_BREAK)

        if self.config.get("auto_start_break"):
            self.root.after(500, self._start)

    def _auto_start_next_work(self):
        self._switch_mode(self.MODE_WORK)
        if self.config.get("auto_start_work"):
            self.root.after(500, self._start)

    def _switch_mode(self, mode):
        self.mode = mode
        if self.is_running or self.is_paused:
            self._reset()
        else:
            self.remaining = self._get_total_seconds()
            self._update_display()
        self._update_mode_labels()

    def _get_total_seconds(self):
        if self.mode == self.MODE_WORK:
            return self.config["work_minutes"] * 60
        elif self.mode == self.MODE_LONG_BREAK:
            return self.config["long_break_minutes"] * 60
        else:
            return self.config["short_break_minutes"] * 60

    # ── Display ───────────────────────────────────────────────────

    def _update_display(self):
        mins = self.remaining // 60
        secs = self.remaining % 60
        self._time_label.configure(text=f"{mins:02d}:{secs:02d}")

        progress = 1.0
        total = self._get_total_seconds()
        if total > 0:
            progress = self.remaining / total

        self._draw_circle(progress)

        # Window title
        mode_text = {"work": "工作", "short_break": "短休息", "long_break": "长休息"}[self.mode]
        if self.is_running:
            self.root.title(f"{mins:02d}:{secs:02d} - {mode_text} - 番茄钟")
        else:
            self.root.title("番茄钟 - Pomodoro Timer")

    def _update_mode_labels(self):
        accent = self.theme["accent"]
        break_accent = self.theme["break_accent"]
        default_fg = self.theme["fg"]

        for mode_id, btn in self._mode_btns.items():
            if mode_id == self.mode:
                color = accent if mode_id == self.MODE_WORK else break_accent
                btn.configure(fg=color, font=self.font_bold_md)
            else:
                btn.configure(fg=default_fg, font=self.font_lg)

        mode_labels = {
            self.MODE_WORK: "工作",
            self.MODE_SHORT_BREAK: "短休息",
            self.MODE_LONG_BREAK: "长休息",
        }
        self._mode_label.configure(text=mode_labels[self.mode])
        self._session_label.configure(text=f"已完成: {self.completed_sessions} 个番茄")

        # Update accent colors
        if self.mode == self.MODE_WORK:
            c = self.theme["accent"]
        else:
            c = self.theme["break_accent"]
        self._start_btn.configure(bg=c)
        # Also update time label to match
        self._time_label.configure(fg=c)

    # ── Circular Progress ─────────────────────────────────────────

    def _on_canvas_resize(self, event):
        self._draw_circle(self.remaining / self._get_total_seconds() if self._get_total_seconds() > 0 else 1.0)

    def _draw_circle(self, progress):
        self._canvas.delete("all")
        w = self._canvas.winfo_width()
        h = self._canvas.winfo_height()
        size = min(w, h) - 4
        if size < 20:
            return

        x0 = (w - size) / 2
        y0 = (h - size) / 2
        x1 = x0 + size
        y1 = y0 + size
        cx = (x0 + x1) / 2
        cy = (y0 + y1) / 2

        # Background circle
        self._canvas.create_oval(
            x0, y0, x1, y1,
            outline=self.theme["progress_bg"],
            width=6,
        )

        if self.mode == self.MODE_WORK:
            color = self.theme["accent"]
        else:
            color = self.theme["break_accent"]

        if progress > 0:
            # Draw arc
            start_angle = 90
            extent = -360 * progress
            self._canvas.create_arc(
                x0, y0, x1, y1,
                start=start_angle, extent=extent,
                outline=color, width=6,
                style=tk.ARC,
            )

        # Center text
        mins = self.remaining // 60
        secs = self.remaining % 60
        self._canvas.create_text(
            cx, cy,
            text=f"{mins:02d}:{secs:02d}",
            font=("TkDefaultFont", int(size * 0.22), "bold"),
            fill=self.theme["fg"],
        )

    # ── Notifications ─────────────────────────────────────────────

    def _play_sound(self):
        if self.config.get("sound_enabled", True):
            try:
                for _ in range(2):
                    winsound.Beep(880, 300)
                    time.sleep(0.1)
            except Exception:
                pass

    def _show_notification(self, title, message):
        try:
            from plyer import notification
            notification.notify(title=title, message=message, timeout=5)
        except Exception:
            pass  # plyer not available, ignore

    # ── Settings Window ───────────────────────────────────────────

    def _open_settings(self):
        if hasattr(self, "_settings_win") and self._settings_win.winfo_exists():
            self._settings_win.lift()
            return

        win = tk.Toplevel(self.root)
        win.title("设置")
        win.geometry("440x520")
        win.configure(bg=self.theme["bg"])
        win.transient(self.root)
        win.grab_set()
        self._settings_win = win

        bg = self.theme["bg"]
        fg = self.theme["fg"]
        label_fg = self.theme["label_fg"]

        main = tk.Frame(win, bg=bg)
        main.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        tk.Label(
            main, text="⏱ 计时设置", font=self.font_bold_lg,
            bg=bg, fg=fg,
        ).pack(anchor=tk.W, pady=(0, 12))

        fields = [
            ("工作时长 (分钟)", "work_minutes"),
            ("短休息时长 (分钟)", "short_break_minutes"),
            ("长休息时长 (分钟)", "long_break_minutes"),
            ("番茄数 → 长休息", "pomodoros_before_long_break"),
        ]

        entries = {}
        for label, key in fields:
            row = tk.Frame(main, bg=bg)
            row.pack(fill=tk.X, pady=4)
            tk.Label(
                row, text=label, font=self.font_md,
                bg=bg, fg=label_fg, width=18, anchor=tk.W,
            ).pack(side=tk.LEFT)
            var = tk.StringVar(value=str(self.config[key]))
            entry = ttk.Entry(row, textvariable=var, width=8, font=self.font_md)
            entry.pack(side=tk.LEFT)
            entries[key] = var

        # Separator
        ttk.Separator(main, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=16)

        tk.Label(
            main, text="🎨 主题", font=self.font_bold_lg,
            bg=bg, fg=fg,
        ).pack(anchor=tk.W, pady=(0, 8))

        theme_var = tk.StringVar(value=self.config.get("theme", "default"))
        theme_frame = tk.Frame(main, bg=bg)
        theme_frame.pack(fill=tk.X)
        for t_name, t_label in [("default", "暗色"), ("light", "明亮"), ("nord", "Nord"), ("dracula", "Dracula")]:
            rb = tk.Radiobutton(
                theme_frame, text=t_label, variable=theme_var, value=t_name,
                bg=bg, fg=fg, selectcolor=bg,
                font=self.font_md,
            )
            rb.pack(side=tk.LEFT, padx=(0, 12))

        # Options
        ttk.Separator(main, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=16)

        tk.Label(
            main, text="🔄 选项", font=self.font_bold_lg,
            bg=bg, fg=fg,
        ).pack(anchor=tk.W, pady=(0, 8))

        checkboxes = {}
        for c_key, c_label, c_default in [
            ("sound_enabled", "启用声音提示", True),
            ("always_on_top", "窗口置顶", False),
            ("auto_start_break", "自动开始休息", False),
            ("auto_start_work", "自动开始工作", False),
        ]:
            var = tk.BooleanVar(value=self.config.get(c_key, c_default))
            cb = tk.Checkbutton(
                main, text=c_label, variable=var,
                bg=bg, fg=fg, selectcolor=bg,
                font=self.font_md,
            )
            cb.pack(anchor=tk.W, pady=2)
            checkboxes[c_key] = var

        # Save button
        btn_frame = tk.Frame(main, bg=bg)
        btn_frame.pack(fill=tk.X, pady=(20, 0))

        def _save():
            for key, var in entries.items():
                try:
                    val = int(var.get())
                    if val < 1:
                        raise ValueError
                    self.config[key] = val
                except ValueError:
                    messagebox.showwarning("输入错误", f"{key} 必须为正整数")
                    return

            new_theme = theme_var.get()
            self.config["theme"] = new_theme

            for key, var in checkboxes.items():
                self.config[key] = var.get()

            self.config["always_on_top"] = checkboxes["always_on_top"].get()
            save_config(self.config)

            # Apply theme changes
            self.theme = THEMES.get(new_theme, THEMES["default"])
            self._apply_theme()

            self.root.attributes("-topmost", self.config["always_on_top"])

            if not self.is_running and not self.is_paused:
                self.remaining = self._get_total_seconds()
                self._update_display()

            win.destroy()

        self._make_btn(
            btn_frame, "保存", _save, 100, 36,
            bg=self.theme["accent"], fg="#FFFFFF",
            hover=self.theme["accent_light"],
        ).pack(side=tk.RIGHT)

        self._make_btn(
            btn_frame, "取消", win.destroy, 80, 36,
            bg=self.theme["btn_bg"], fg=self.theme["btn_fg"],
            hover=self.theme["btn_hover"],
        ).pack(side=tk.RIGHT, padx=(0, 10))

    def _apply_theme(self):
        bg = self.theme["bg"]
        fg = self.theme["fg"]
        card = self.theme["card_bg"]
        label_fg = self.theme["label_fg"]

        self.root.configure(bg=bg)
        self._main_frame.configure(bg=bg)
        for w in self._main_frame.winfo_children():
            self._apply_widget_theme(w)
        self._update_mode_labels()
        self._update_display()

    def _apply_widget_theme(self, widget):
        bg = self.theme["bg"]
        card = self.theme["card_bg"]
        try:
            if isinstance(widget, (tk.Frame, tk.LabelFrame)):
                widget.configure(bg=bg)
        except Exception:
            pass
        try:
            for child in widget.winfo_children():
                self._apply_widget_theme(child)
        except Exception:
            pass
        self._card.configure(bg=card)
        self._canvas.configure(bg=card)
        self._canvas_bg.configure(bg=card)
        self._canvas_frame.configure(bg=card)

    def _on_window_resize(self, event):
        pass

    def on_close(self):
        if self.is_running:
            if not messagebox.askokcancel("退出", "计时正在进行中，确定要退出吗?"):
                return
        self.root.destroy()


def main():
    root = tk.Tk()
    app = PomodoroTimer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
