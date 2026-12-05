# -*- coding: utf-8 -*-
"""
Neitoset AI — GUI чат (tkinter, без внешних зависимостей).

Полностью закруглённые кнопки (нарисованы на Canvas — не ломаются),
индикатор «🧠 Думает...» с показом времени размышления на каждый ответ.
Запуск:  python3 app.py
"""

import queue
import threading
import time
import tkinter as tk
from tkinter import font as tkfont

from neitoset_ai import NeitosetAI

# ---------- Палитра ----------
BG        = "#101418"   # фон окна
PANEL     = "#171c22"   # фон чата
BUBBLE_ME = "#2b5cff"
BUBBLE_AI = "#232a33"
TEXT      = "#eef2f6"
TEXT_DIM  = "#9aa7b4"
ACCENT    = "#2b5cff"
ACCENT_HV = "#4a76ff"
GREEN     = "#2ecc8f"
GREEN_HV  = "#43e3a6"
RED       = "#e05561"
RED_HV    = "#f0707c"


class RoundButton(tk.Canvas):
    """Закруглённая кнопка, нарисованная на Canvas — стабильная, не ломается."""

    def __init__(self, master, text="", command=None, bg_color=ACCENT,
                 hover_color=ACCENT_HV, fg=TEXT, width=140, height=44, radius=22,
                 font=None):
        super().__init__(master, width=width, height=height, bg=master.cget("bg"),
                         highlightthickness=0, bd=0)
        self.command = command
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.fg = fg
        self.text = text
        self.radius = radius
        self.w = width
        self.h = height
        self._font = font or tkfont.Font(family="Segoe UI", size=12, weight="bold")
        self._enabled = True
        self._draw(bg_color)
        self.bind("<Enter>", lambda e: self._draw(self.hover_color if self._enabled else "#2a3038"))
        self.bind("<Leave>", lambda e: self._draw(self.bg_color if self._enabled else "#2a3038"))
        self.bind("<Button-1>", self._on_click)
        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, event):
        self.w, self.h = event.width, event.height

    def _draw(self, color):
        self.delete("all")
        r = min(self.radius, self.h // 2, self.w // 2)
        self._round_rect(1, 1, self.w - 1, self.h - 1, r, color)
        self.create_text(self.w // 2, self.h // 2, text=self.text, fill=self.fg,
                         font=self._font)

    def _round_rect(self, x1, y1, x2, y2, r, color):
        pts = [x1+r,y1, x2-r,y1, x2,y1, x2,y1+r, x2,y2-r, x2,y2,
               x2-r,y2, x1+r,y2, x1,y2, x1,y2-r, x1,y1+r, x1,y1]
        self.create_polygon(pts, smooth=True, fill=color, outline="")

    def _on_click(self, _):
        if self._enabled and self.command:
            self.command()

    def set_enabled(self, state: bool):
        self._enabled = state
        self._draw(self.bg_color if state else "#2a3038")

    def config_text(self, text):
        self.text = text
        self._draw(self.bg_color if self._enabled else "#2a3038")


class ChatBubble(tk.Frame):
    """Пузырь сообщения со скруглением (Canvas, рисуется по размеру label)."""

    def __init__(self, master, who, text, think_time=None):
        me = who == "Ты"
        color = BUBBLE_ME if me else BUBBLE_AI
        super().__init__(master, bg=PANEL)
        self.pack(fill="x", padx=14, pady=6, anchor="e" if me else "w")

        self._canvas = tk.Canvas(self, bg=PANEL, highlightthickness=0, bd=0)
        full = text + (f"\n🧠 думал(а): {think_time} сек" if think_time else "")
        self._label = tk.Label(self._canvas, text=full, bg=color, fg=TEXT,
                               font=("Segoe UI", 11), justify="left", wraplength=520,
                               padx=16, pady=10)
        self._win = self._canvas.create_window(1, 1, window=self._label, anchor="nw")
        self._color = color
        self._redraw_pending = False
        self._label.bind("<Configure>", lambda e: self._schedule_redraw())
        self._canvas.pack()
        self.after(40, self._redraw)

    def _schedule_redraw(self):
        if not self._redraw_pending:
            self._redraw_pending = True
            self.after(15, self._redraw)

    def _redraw(self):
        self._redraw_pending = False
        try:
            self._canvas.update_idletasks()
            lw, lh = self._label.winfo_width(), self._label.winfo_height()
            if lw <= 1 or lh <= 1:
                lw, lh = self._label.winfo_reqwidth(), self._label.winfo_reqheight()
            w, h = lw + 2, lh + 2
            self._canvas.config(width=w, height=h)
            c = self._color
            r = 18
            self._canvas.delete("bg")
            pts = [r,0, w-r,0, w,0, w,r, w,h-r, w,h, w-r,h, r,h, 0,h, 0,h-r, 0,r, 0,0]
            self._canvas.create_polygon(pts, smooth=True, fill=c, outline="", tags="bg")
            self._canvas.tag_lower("bg")
        except tk.TclError:
            pass  # виджет уже удалён


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Neitoset AI 🧠")
        self.geometry("760x600")
        self.minsize(560, 460)
        self.configure(bg=BG)

        self.ai = NeitosetAI()
        self.busy = False
        self._result_q = queue.Queue()
        self.after(80, self._poll_result)

        # ---- Верхняя панель ----
        top = tk.Frame(self, bg=BG)
        top.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(top, text="Neitoset AI", bg=BG, fg=TEXT,
                 font=("Segoe UI", 17, "bold")).pack(side="left")
        self.status_lbl = tk.Label(top, text="● онлайн", bg=BG, fg=GREEN,
                                   font=("Segoe UI", 11, "bold"))
        self.status_lbl.pack(side="right")

        # ---- Чат ----
        chat_frame = tk.Frame(self, bg=PANEL)
        chat_frame.pack(fill="both", expand=True, padx=14)
        self.canvas = tk.Canvas(chat_frame, bg=PANEL, highlightthickness=0, bd=0)
        vsb = tk.Scrollbar(chat_frame, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=PANEL)
        self.inner_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.inner_id, width=e.width))
        # колесо мыши
        for w in (self.canvas, self.inner):
            w.bind_all("<MouseWheel>", lambda e: self.canvas.yview_scroll(int(-e.delta / 120), "units"))
            w.bind_all("<Button-4>", lambda e: self.canvas.yview_scroll(-2, "units"))
            w.bind_all("<Button-5>", lambda e: self.canvas.yview_scroll(2, "units"))

        # ---- Индикатор «думает» ----
        self.think_lbl = tk.Label(self, text="", bg=BG, fg=ACCENT_HV,
                                  font=("Segoe UI", 11, "bold"))
        self.think_lbl.pack(fill="x", padx=20, pady=(6, 0))

        # ---- Нижняя панель ----
        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill="x", padx=14, pady=12)

        entry_wrap = tk.Frame(bottom, bg="#1d242c")  # псевдо-скругление через отступы
        entry_wrap.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.entry = tk.Entry(entry_wrap, bg="#1d242c", fg=TEXT, insertbackground=TEXT,
                              font=("Segoe UI", 12), relief="flat", highlightthickness=1,
                              highlightbackground="#2c3540", highlightcolor=ACCENT)
        self.entry.pack(fill="x", ipady=12, padx=4, pady=2)
        self.entry.focus_set()
        self.entry.bind("<Return>", lambda e: self.send())

        self.btn_send = RoundButton(bottom, text="Отправить ➤", command=self.send,
                                    bg_color=GREEN, hover_color=GREEN_HV, width=150)
        self.btn_send.pack(side="left", padx=(0, 8))

        self.btn_clear = RoundButton(bottom, text="Очистить", command=self.clear_chat,
                                     bg_color=RED, hover_color=RED_HV, width=120)
        self.btn_clear.pack(side="left")

        self.entry.bind("<KeyRelease>", self._typing_hint)

        self.add_bubble("AI", "Привет! Я Neitoset AI 🧠 Спрашивай что угодно — "
                              "я отвечаю почти на всё: математика, факты, перевод, "
                              "шутки, рассуждения. Даже «1» — и на это есть ответ!")

    def _typing_hint(self, _):
        txt = self.entry.get().strip()
        if not self.busy:
            self.status_lbl.config(text=f"печатаешь… ({len(txt)})" if txt else "● онлайн",
                                   fg="#f0b429" if txt else GREEN)

    def add_bubble(self, who, text, think_time=None):
        ChatBubble(self.inner, who, text, think_time)
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1.0)

    def send(self):
        if self.busy:
            return
        text = self.entry.get().strip()
        if not text:
            return
        self.entry.delete(0, "end")
        self.add_bubble("Ты", text)
        self.busy = True
        self.btn_send.set_enabled(False)
        self.btn_send.config_text("Думаю… ⏳")
        self.status_lbl.config(text="🧠 думает…", fg=ACCENT_HV)

        # Анимация точек + засечка времени
        self._dots_i = 0
        self._t0 = time.time()

        def tick():
            if not self.busy:
                return
            self._dots_i = (self._dots_i + 1) % 4
            elapsed = time.time() - self._t0
            self.think_lbl.config(text="🧠 Думает" + "." * self._dots_i + f"  ({elapsed:.1f} сек)")
            self.after(120, tick)

        tick()
        threading.Thread(target=self._worker, args=(text,), daemon=True).start()

    def _worker(self, text):
        answer, _ = self.ai.respond(text)
        took = round(time.time() - self._t0, 2)
        # Кладём результат в очередь — главный поток заберёт его сам.
        # (after() из рабочего потока может не сработать до входа в mainloop)
        self._result_q.put((answer, took))

    def _poll_result(self):
        try:
            while True:
                answer, took = self._result_q.get_nowait()
                if self.busy:
                    self._finish(answer, took)
        except queue.Empty:
            pass
        self.after(80, self._poll_result)

    def _finish(self, answer, took):
        self.busy = False
        self.think_lbl.config(text="")
        self.status_lbl.config(text="● онлайн", fg=GREEN)
        self.btn_send.set_enabled(True)
        self.btn_send.config_text("Отправить ➤")
        self.add_bubble("AI", answer, think_time=took)
        self.entry.focus_set()

    def clear_chat(self):
        was_busy = self.busy
        self.busy = False  # отменяем индикатор/ождающие ответы
        for child in self.inner.winfo_children():
            child.destroy()
        if not was_busy:
            self.think_lbl.config(text="")
        self.add_bubble("AI", "Чат очищен. О чём поговорим?")


if __name__ == "__main__":
    App().mainloop()
