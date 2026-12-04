"""Modern rounded Canvas-based UI primitives using only Python's standard library."""
import sys
import tkinter as tk
from tkinter import ttk

FONT_FAMILY = "Segoe UI" if sys.platform.startswith("win") else "Helvetica"
MONO_FONT = "Consolas" if sys.platform.startswith("win") else "Courier New"

LIGHT_THEME = {
    "mode": "light",
    "bg_app": "#F3F5F8",
    "bg_card": "#FFFFFF",
    "bg_subtle": "#F7F9FB",
    "bg_table_head": "#EEF2F7",
    "bg_sidebar": "#172B4D",
    "bg_sidebar_card": "#1F365E",
    "bg_sidebar_hover": "#233D6B",
    "bg_sidebar_active": "#F58220",
    "topbar_bg": "#172B4D",
    "topbar_fg": "#FFFFFF",
    "topbar_sub": "#B8C4D6",
    "navy": "#172B4D",
    "navy_border": "#284577",
    "navy_soft": "#E9EEF5",
    "border": "#E1E6ED",
    "border_strong": "#CBD4E1",
    "shadow": "#E4E9F0",
    "text": "#252B36",
    "text_secondary": "#788397",
    "text_muted": "#788397",
    "input_bg": "#FFFFFF",
    "primary": "#F58220",
    "primary_hover": "#DC6E12",
    "primary_soft": "#FFF2E6",
    "success": "#16A36A",
    "success_hover": "#128556",
    "success_soft": "#EAF8F1",
    "warning": "#F5A623",
    "warning_text": "#B9770E",
    "warning_soft": "#FEF6E6",
    "danger": "#E54848",
    "danger_hover": "#C93636",
    "danger_soft": "#FDECEC",
    "chart_bar": "#172B4D",
    "chart_bar_muted": "#AEBDD1",
    "chart_daily": "#172B4D",
    "chart_daily_hover": "#F58220",
}

DARK_THEME = {
    "mode": "dark",
    "bg_app": "#0B1324",
    "bg_card": "#121E36",
    "bg_subtle": "#182744",
    "bg_table_head": "#1B2C4D",
    "bg_sidebar": "#0E1A30",
    "bg_sidebar_card": "#172B4D",
    "bg_sidebar_hover": "#1F365E",
    "bg_sidebar_active": "#F58220",
    "topbar_bg": "#0E1A30",
    "topbar_fg": "#F1F5F9",
    "topbar_sub": "#94A3B8",
    "navy": "#172B4D",
    "navy_border": "#263D69",
    "navy_soft": "#1C3159",
    "border": "#233559",
    "border_strong": "#324A78",
    "shadow": "#070D1A",
    "text": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#94A3B8",
    "input_bg": "#0F1A2E",
    "primary": "#F58220",
    "primary_hover": "#DC6E12",
    "primary_soft": "#3B2818",
    "success": "#22C57E",
    "success_hover": "#16A36A",
    "success_soft": "#103227",
    "warning": "#F5A623",
    "warning_text": "#FBBF49",
    "warning_soft": "#362812",
    "danger": "#F05A5A",
    "danger_hover": "#E54848",
    "danger_soft": "#3B1A22",
    "chart_bar": "#4C6FA8",
    "chart_bar_muted": "#2D4570",
    "chart_daily": "#5C82BE",
    "chart_daily_hover": "#F58220",
}

LIGHT_DONUT = ["#172B4D", "#F58220", "#16A36A", "#F5A623", "#788397", "#E54848"]
DARK_DONUT = ["#4C6FA8", "#F58220", "#22C57E", "#F5A623", "#94A3B8", "#F05A5A"]

THEME = dict(LIGHT_THEME)
DONUT_PALETTE = list(LIGHT_DONUT)


def set_theme_mode(mode: str) -> str:
    """Switch active palette between 'light' and 'dark' in place."""
    norm = "dark" if str(mode).lower() == "dark" else "light"
    THEME.clear()
    THEME.update(DARK_THEME if norm == "dark" else LIGHT_THEME)
    DONUT_PALETTE[:] = DARK_DONUT if norm == "dark" else LIGHT_DONUT
    return norm


def font(size=10, weight="normal"):
    return (FONT_FAMILY, size, weight)


def money(value) -> str:
    return f"{float(value or 0):,.2f}"


def compact_num(value: float) -> str:
    v = abs(float(value))
    sign = "-" if value < 0 else ""
    if v >= 1_000_000:
        return f"{sign}{v / 1_000_000:.1f}M"
    if v >= 1_000:
        return f"{sign}{v / 1_000:.1f}k"
    if v == int(v):
        return f"{sign}{int(v)}"
    return f"{sign}{v:.0f}"


def draw_rounded_rect(canvas, x1, y1, x2, y2, r=12, **kwargs):
    """Draw a smooth rounded rectangle on a Tkinter Canvas."""
    w = max(0, x2 - x1)
    h = max(0, y2 - y1)
    r = max(0, min(r, w / 2, h / 2))
    if r < 1:
        return canvas.create_rectangle(x1, y1, x2, y2, **kwargs)
    pts = [
        x1 + r, y1,
        x1 + r, y1,
        x2 - r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, splinesteps=20, **kwargs)


def draw_top_rounded_rect(canvas, x1, y1, x2, y2, r=6, **kwargs):
    """Draw a bar with rounded top corners and flat bottom."""
    w = max(0, x2 - x1)
    h = max(0, y2 - y1)
    r = max(0, min(r, w / 2, h))
    if r < 1:
        return canvas.create_rectangle(x1, y1, x2, y2, **kwargs)
    pts = [
        x1, y2,
        x1, y2,
        x1, y1 + r,
        x1, y1 + r,
        x1, y1,
        x1 + r, y1,
        x1 + r, y1,
        x2 - r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y1 + r,
        x2, y2,
        x2, y2,
    ]
    return canvas.create_polygon(pts, smooth=True, splinesteps=16, **kwargs)


class RoundedCard(tk.Canvas):
    """Floating rounded card with soft shadow, optional header, and inner frame."""

    def __init__(self, parent, *, bg_parent=None, card_bg=None,
                 border_color=None, radius=16, shadow=True,
                 title=None, subtitle=None, padding=16, auto_height=False,
                 accent_top=None):
        bg_parent = bg_parent or parent.cget("bg")
        card_bg = card_bg or THEME["bg_card"]
        border_color = border_color or THEME["border"]
        super().__init__(parent, bg=bg_parent, highlightthickness=0, bd=0)
        self.card_bg = card_bg
        self.border_color = border_color
        self.radius = radius
        self.shadow = shadow
        self.padding = padding
        self.auto_height = auto_height
        self.accent_top = accent_top
        self._margin = 4 if shadow else 1

        self.inner = tk.Frame(self, bg=card_bg, bd=0, highlightthickness=0)
        self.header_right = None

        if title:
            hdr = tk.Frame(self.inner, bg=card_bg)
            hdr.pack(fill="x", padx=padding, pady=(padding, 6))
            left = tk.Frame(hdr, bg=card_bg)
            left.pack(side="left", fill="x", expand=True)
            tk.Label(left, text=title, bg=card_bg, fg=THEME["text"],
                     font=font(11, "bold"), anchor="w").pack(anchor="w")
            if subtitle:
                tk.Label(left, text=subtitle, bg=card_bg, fg=THEME["text_muted"],
                         font=font(9), anchor="w").pack(anchor="w", pady=(1, 0))
            self.header_right = tk.Frame(hdr, bg=card_bg)
            self.header_right.pack(side="right", anchor="n")
            tk.Frame(self.inner, bg=THEME["border"], height=1).pack(fill="x", padx=padding, pady=(4, 0))

        self.body = tk.Frame(self.inner, bg=card_bg, bd=0, highlightthickness=0)
        self.body.pack(fill="both", expand=True, padx=padding,
                       pady=(10 if title else padding, padding))

        self._win_id = self.create_window(0, 0, window=self.inner, anchor="nw")
        self._cur_h = 0
        self.bind("<Configure>", self._on_canvas_resize)
        if auto_height:
            self.inner.bind("<Configure>", self._on_inner_resize)

    def _on_inner_resize(self, _event):
        if not self.auto_height:
            return
        req_h = self.inner.winfo_reqheight() + self._margin * 2 + 4
        if abs(req_h - self._cur_h) > 1:
            self._cur_h = req_h
            self.configure(height=req_h)

    def _on_canvas_resize(self, event):
        w, h = event.width, event.height
        if w < 20 or h < 20:
            return
        self.delete("card_bg")
        m = self._margin
        x1, y1, x2, y2 = m, m - (2 if self.shadow else 0), w - m, h - m - (1 if self.shadow else 0)
        y1 = max(1, y1)
        if self.shadow:
            draw_rounded_rect(self, x1 + 1, y1 + 3, x2 + 1, y2 + 3, r=self.radius,
                              fill=THEME["shadow"], outline="", tags="card_bg")
        draw_rounded_rect(self, x1, y1, x2, y2, r=self.radius,
                          fill=self.card_bg, outline=self.border_color, width=1, tags="card_bg")
        if self.accent_top:
            draw_rounded_rect(self, x1 + 16, y1, x2 - 16, y1 + 4, r=2,
                              fill=self.accent_top, outline="", tags="card_bg")
        self.tag_lower("card_bg")

        pad_in = 4
        iw = max(10, (x2 - x1) - pad_in * 2)
        ih = max(10, (y2 - y1) - pad_in * 2 - (4 if self.accent_top else 0))
        iy = y1 + pad_in + (4 if self.accent_top else 0)
        self.coords(self._win_id, x1 + pad_in, iy)
        if self.auto_height:
            self.itemconfigure(self._win_id, width=iw)
        else:
            self.itemconfigure(self._win_id, width=iw, height=ih)


class RoundedButton(tk.Canvas):
    """Smooth pill/rounded button with hover feedback."""

    def _palette(self, variant):
        variants = {
            "primary": (THEME["primary"], THEME["primary_hover"], "#FFFFFF", ""),
            "navy": (THEME["navy"], THEME["bg_sidebar_hover"], "#FFFFFF", ""),
            "success": (THEME["success"], THEME["success_hover"], "#FFFFFF", ""),
            "danger": (THEME["danger_soft"], THEME["danger"], THEME["danger"], THEME["danger"]),
            "secondary": (THEME["bg_card"], THEME["bg_subtle"], THEME["text"], THEME["border_strong"]),
            "subtle": (THEME["bg_subtle"], THEME["border"], THEME["text"], THEME["border"]),
            "dark": (THEME["navy"], THEME["bg_sidebar_hover"], "#FFFFFF", THEME["navy_border"]),
        }
        return variants.get(variant, variants["secondary"])

    def __init__(self, parent, text="", command=None, variant="secondary",
                 radius=10, padx=14, pady=7, height=34, width=None,
                 btn_font=None, bg_parent=None):
        bg_parent = bg_parent or parent.cget("bg")
        self.variant = variant
        self.fill, self.hover_fill, self.fg, self.outline = self._palette(variant)
        self.command = command
        self.radius = radius
        self._text = text
        self._font = btn_font or font(9, "bold")
        self._hover = False
        self._pressed = False

        if width is None:
            # Measure text cleanly with temporary label font metrics
            tmp = tk.Label(parent, text=text, font=self._font)
            req_w = tmp.winfo_reqwidth()
            tmp.destroy()
            width = max(68, req_w + padx * 2)

        self._init_w = width
        self._init_h = height
        super().__init__(parent, width=width, height=height, bg=bg_parent,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonPress-1>", lambda e: self._on_press())
        self.bind("<ButtonRelease-1>", lambda e: self._on_release(e))

    def configure_text(self, text):
        self._text = text
        self._draw()

    def _set_hover(self, state):
        self._hover = state
        if not state:
            self._pressed = False
        self._draw()

    def _on_press(self):
        self._pressed = True
        self._draw()

    def _on_release(self, event):
        was_pressed = self._pressed
        self._pressed = False
        self._draw()
        if was_pressed and self.command:
            w, h = self.winfo_width(), self.winfo_height()
            if 0 <= event.x <= w and 0 <= event.y <= h:
                self.command()

    def _draw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 10:
            w = self._init_w
        if h <= 10:
            h = self._init_h
        fill = self.hover_fill if (self._hover or self._pressed) else self.fill
        fg = "#FFFFFF" if (self.variant == "danger" and (self._hover or self._pressed)) else self.fg
        draw_rounded_rect(self, 1, 1, w - 1, h - 1, r=self.radius,
                          fill=fill, outline=self.outline, width=1 if self.outline else 0)
        self.create_text(w / 2, h / 2, text=self._text, fill=fg, font=self._font)


class RoundedEntry(tk.Canvas):
    """Modern rounded text input with focus ring, optional prefix icon, and clear/eye action."""

    def __init__(self, parent, textvariable=None, show="", width=None, height=38,
                 radius=11, bg_parent=None, field_bg=None, justify="left",
                 prefix=None, placeholder="", input_font=None, allow_clear=False):
        bg_parent = bg_parent or parent.cget("bg")
        field_bg = field_bg or THEME["input_bg"]
        self._init_w = width or 200
        self._init_h = height
        super().__init__(parent, height=height, width=self._init_w, bg=bg_parent,
                         highlightthickness=0, bd=0)
        self.field_bg = field_bg
        self.radius = radius
        self.focused = False
        self.placeholder = placeholder
        self.var = textvariable or tk.StringVar()
        self._show_char = show

        self.entry = tk.Entry(
            self,
            textvariable=self.var,
            show=show,
            justify=justify,
            font=input_font or font(10),
            bg=field_bg,
            fg=THEME["text"],
            insertbackground=THEME["primary"],
            relief="flat",
            bd=0,
            highlightthickness=0,
        )
        self.prefix_lbl = None
        if prefix:
            self.prefix_lbl = tk.Label(self, text=prefix, bg=field_bg, fg=THEME["text_muted"],
                                       font=font(10))
            self._prefix_win = self.create_window(12, height / 2, window=self.prefix_lbl, anchor="w")
        else:
            self._prefix_win = None

        self.clear_lbl = None
        if allow_clear:
            self.clear_lbl = tk.Label(self, text="✕", bg=field_bg, fg=THEME["text_muted"],
                                      font=font(9, "bold"), cursor="hand2")
            self.clear_lbl.bind("<Button-1>", lambda e: self._clear())
            self._clear_win = self.create_window(0, height / 2, window=self.clear_lbl, anchor="e")
        else:
            self._clear_win = None

        self._entry_win = self.create_window(0, height / 2, window=self.entry, anchor="w")

        self.entry.bind("<FocusIn>", lambda e: self._set_focus(True))
        self.entry.bind("<FocusOut>", lambda e: self._set_focus(False))
        self.bind("<Button-1>", lambda e: self.entry.focus_set())
        self.bind("<Configure>", lambda e: self._layout())

    def _clear(self):
        self.var.set("")
        self.entry.focus_set()

    def _set_focus(self, state):
        self.focused = state
        self._layout()

    def _layout(self):
        self.delete("border")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 40:
            w = self._init_w
        if h <= 20:
            h = self._init_h
        outline = THEME["primary"] if self.focused else THEME["border_strong"]
        bw = 2 if self.focused else 1
        draw_rounded_rect(self, 1, 1, w - 1, h - 1, r=self.radius,
                          fill=self.field_bg, outline=outline, width=bw, tags="border")
        self.tag_lower("border")

        left_x = 12
        if self._prefix_win is not None:
            self.coords(self._prefix_win, 12, h / 2)
            left_x = 34

        right_pad = 12
        if self._clear_win is not None:
            self.coords(self._clear_win, w - 12, h / 2)
            right_pad = 30

        ew = max(20, w - left_x - right_pad)
        self.coords(self._entry_win, left_x, h / 2)
        self.itemconfigure(self._entry_win, width=ew)

    def bind_return(self, callback):
        self.entry.bind("<Return>", callback)

    def focus_set(self):
        self.entry.focus_set()

    def configure_show(self, show_val):
        self.entry.configure(show=show_val)


class PillBadge(tk.Canvas):
    """Compact rounded status/metric pill."""

    def __init__(self, parent, text="", bg_color=None,
                 fg_color=None, bg_parent=None, badge_font=None):
        bg_parent = bg_parent or parent.cget("bg")
        bg_color = bg_color or THEME["primary_soft"]
        fg_color = fg_color or THEME["primary"]
        self._font = badge_font or font(8, "bold")
        self._text = text
        self._bg_color = bg_color
        self._fg_color = fg_color
        super().__init__(parent, height=24, width=90, bg=bg_parent, highlightthickness=0, bd=0)
        self.set(text, bg_color, fg_color)

    def set(self, text, bg_color=None, fg_color=None):
        self._text = text
        if bg_color is not None:
            self._bg_color = bg_color
        if fg_color is not None:
            self._fg_color = fg_color
        tmp = tk.Label(self, text=text, font=self._font)
        w = max(44, tmp.winfo_reqwidth() + 18)
        tmp.destroy()
        self.configure(width=w, height=24)
        self.delete("all")
        draw_rounded_rect(self, 1, 1, w - 1, 23, r=11, fill=self._bg_color, outline="")
        self.create_text(w / 2, 12, text=self._text, fill=self._fg_color, font=self._font)


class DonutChartCanvas(tk.Canvas):
    """Clean vector donut chart with center total and interactive hover slice highlight."""

    def __init__(self, parent, size=190, bg=None):
        bg = bg or THEME["bg_card"]
        super().__init__(parent, width=size, height=size, bg=bg, highlightthickness=0, bd=0)
        self.slices = []
        self.center_title = ""
        self.center_sub = ""
        self.bind("<Configure>", lambda e: self.redraw())

    def set_data(self, slices, center_title="", center_sub=""):
        """slices: list of (label, value, color)."""
        self.slices = [(l, max(0.0, float(v)), c) for l, v, c in slices if float(v) > 0]
        self.center_title = center_title
        self.center_sub = center_sub
        self.redraw()

    def redraw(self):
        self.delete("all")
        w = self.winfo_width() or int(self.cget("width"))
        h = self.winfo_height() or int(self.cget("height"))
        cx, cy = w / 2, h / 2
        outer_r = max(36, min(w, h) / 2 - 10)
        inner_r = outer_r * 0.60

        total = sum(v for _, v, _ in self.slices)
        if total <= 0:
            self.create_oval(cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r,
                             fill=THEME["border"], outline="")
            self.create_oval(cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r,
                             fill=THEME["bg_card"], outline="")
            self.create_text(cx, cy, text="No sales", fill=THEME["text_muted"], font=font(9, "bold"))
            return

        start = 90.0
        for _, val, color in self.slices:
            extent = -(val / total) * 360.0
            if len(self.slices) == 1:
                self.create_oval(cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r,
                                 fill=color, outline=THEME["bg_card"], width=2)
            else:
                self.create_arc(cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r,
                                start=start, extent=extent, fill=color,
                                outline=THEME["bg_card"], width=2, style="pieslice")
            start += extent

        self.create_oval(cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r,
                         fill=THEME["bg_card"], outline="")
        if self.center_title:
            self.create_text(cx, cy - 7, text=self.center_title,
                             fill=THEME["text"], font=font(11, "bold"))
        if self.center_sub:
            self.create_text(cx, cy + 11, text=self.center_sub,
                             fill=THEME["text_muted"], font=font(8))


class BarChartCanvas(tk.Canvas):
    """Rounded-top vector bar chart with gridlines, hover tooltips, and click support."""

    def __init__(self, parent, height=235, bar_color=None,
                 highlight_color=None, hover_color=None, on_click=None):
        super().__init__(parent, height=height, bg=THEME["bg_card"],
                         highlightthickness=0, bd=0)
        self.bar_color = bar_color or THEME["chart_bar"]
        self.highlight_color = highlight_color or THEME["primary"]
        self.hover_color = hover_color
        self.on_click = on_click
        self.items_data = []
        self.highlight_index = None
        self.hover_index = None
        self.bar_boxes = []
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)

    def set_data(self, items, highlight_index=None):
        self.items_data = items or []
        self.highlight_index = highlight_index
        self.hover_index = None
        self.redraw()

    def redraw(self):
        self.delete("all")
        self.bar_boxes = []
        w = self.winfo_width()
        h = self.winfo_height()
        if w < 120 or h < 100:
            return

        pad_l, pad_r, pad_t, pad_b = 56, 16, 22, 34
        plot_w = max(10, w - pad_l - pad_r)
        plot_h = max(10, h - pad_t - pad_b)

        if not self.items_data:
            self.create_text(w / 2, h / 2, text="No data for this period",
                             fill=THEME["text_muted"], font=font(10))
            return

        max_val = max((d["value"] for d in self.items_data), default=0.0)
        if max_val <= 0:
            max_val = 100.0
        else:
            mag = 10 ** max(0, len(str(int(max_val))) - 1)
            step = mag / 2 if max_val / mag <= 2 else mag
            max_val = (int(max_val / step) + 1) * step

        steps = 4
        for i in range(steps + 1):
            frac = i / steps
            y = pad_t + plot_h - frac * plot_h
            val = max_val * frac
            color = THEME["border_strong"] if i == 0 else THEME["bg_app"]
            self.create_line(pad_l, y, w - pad_r, y, fill=color, width=1)
            self.create_text(pad_l - 8, y, text=compact_num(val), anchor="e",
                             fill=THEME["text_muted"], font=font(8))

        n = len(self.items_data)
        slot_w = plot_w / n
        bar_w = max(6, min(36, slot_w * 0.60))
        base_y = pad_t + plot_h

        for idx, item in enumerate(self.items_data):
            cx = pad_l + slot_w * (idx + 0.5)
            val = max(0.0, float(item["value"]))
            bar_h = (val / max_val) * plot_h if max_val > 0 else 0
            if val > 0 and bar_h < 5:
                bar_h = 5
            x1 = cx - bar_w / 2
            x2 = cx + bar_w / 2
            y1 = base_y - bar_h

            is_hi = idx == self.highlight_index
            is_hov = idx == self.hover_index
            if val <= 0:
                fill = THEME["border"]
                draw_top_rounded_rect(self, x1, base_y - 3, x2, base_y, r=2, fill=fill, outline="")
                y1 = base_y - 3
            else:
                if is_hov:
                    fill = self.hover_color or (THEME["primary_hover"] if self.highlight_index is not None else THEME["primary"])
                elif is_hi:
                    fill = self.highlight_color
                else:
                    fill = self.bar_color
                draw_top_rounded_rect(self, x1, y1, x2, base_y, r=min(7, bar_w / 2), fill=fill, outline="")

            if is_hi and val > 0:
                self.create_oval(cx - 3.5, y1 - 9, cx + 3.5, y1 - 2,
                                 fill=self.highlight_color, outline="")

            show_lbl = not (n > 20 and slot_w < 22 and (idx % 2 == 1) and idx != n - 1)
            if show_lbl:
                self.create_text(cx, base_y + 15, text=item["label"],
                                 fill=THEME["text"] if is_hi else THEME["text_muted"],
                                 font=font(8, "bold" if is_hi else "normal"))

            self.bar_boxes.append((pad_l + slot_w * idx, pad_t, pad_l + slot_w * (idx + 1), base_y, idx, cx, y1))

        if self.hover_index is not None and 0 <= self.hover_index < len(self.items_data):
            self._draw_tooltip(self.hover_index, w, h)

    def _draw_tooltip(self, idx, canvas_w, canvas_h):
        item = self.items_data[idx]
        lines = item.get("tooltip") or [f"{item['label']}: {money(item['value'])}"]
        box_info = next((b for b in self.bar_boxes if b[4] == idx), None)
        if not box_info:
            return
        _, _, _, _, _, cx, top_y = box_info

        line_h = 16
        max_chars = max(len(ln) for ln in lines)
        tw = max(136, max_chars * 7 + 22)
        th = len(lines) * line_h + 16
        tx = min(max(8, cx - tw / 2), canvas_w - tw - 8)
        ty = top_y - th - 10
        if ty < 4:
            ty = min(canvas_h - th - 8, top_y + 10)

        draw_rounded_rect(self, tx + 2, ty + 3, tx + tw + 2, ty + th + 3, r=10,
                          fill=THEME["border_strong"], outline="")
        draw_rounded_rect(self, tx, ty, tx + tw, ty + th, r=10,
                          fill=THEME["bg_sidebar"], outline=THEME["navy_border"])
        for i, ln in enumerate(lines):
            self.create_text(tx + 11, ty + 9 + i * line_h, text=ln, anchor="nw",
                             fill="#FFFFFF" if i == 0 else "#CBD5E1",
                             font=font(8, "bold" if i == 0 else "normal"))

    def _on_motion(self, event):
        found = None
        for x1, y1, x2, y2, idx, _, _ in self.bar_boxes:
            if x1 <= event.x <= x2 and y1 - 10 <= event.y <= y2 + 20:
                found = idx
                break
        if found != self.hover_index:
            self.hover_index = found
            self.configure(cursor="hand2" if (found is not None and self.on_click) else "")
            self.redraw()

    def _on_leave(self, _event):
        if self.hover_index is not None:
            self.hover_index = None
            self.configure(cursor="")
            self.redraw()

    def _on_click(self, event):
        if not self.on_click:
            return
        for x1, y1, x2, y2, idx, _, _ in self.bar_boxes:
            if x1 <= event.x <= x2 and y1 - 10 <= event.y <= y2 + 20:
                self.on_click(idx, self.items_data[idx])
                break


class ModernScrollbar(tk.Canvas):
    """Sleek thin pill scrollbar with no arrow buttons."""

    def __init__(self, parent, command=None, bg_parent=None, width=10):
        bg_parent = bg_parent or parent.cget("bg")
        super().__init__(parent, width=width, bg=bg_parent, highlightthickness=0, bd=0)
        self.command = command
        self._lo = 0.0
        self._hi = 1.0
        self._hover = False
        self._dragging = False
        self._drag_offset = 0.0

        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)

    def set(self, first, last):
        self._lo = max(0.0, min(1.0, float(first)))
        self._hi = max(0.0, min(1.0, float(last)))
        self._draw()

    def _set_hover(self, state):
        self._hover = state
        self._draw()

    def _thumb_coords(self):
        h = max(20, self.winfo_height())
        pad = 3
        usable = max(10, h - pad * 2)
        span = self._hi - self._lo
        thumb_h = max(28, span * usable)
        max_top = pad + usable - thumb_h
        frac = self._lo / max(1e-6, 1.0 - span) if span < 0.999 else 0.0
        y1 = pad + frac * max(0.0, max_top - pad)
        y2 = y1 + thumb_h
        return y1, y2, pad, usable, thumb_h

    def _draw(self):
        self.delete("all")
        if self._lo <= 0.001 and self._hi >= 0.999:
            self.configure(cursor="")
            return
        self.configure(cursor="hand2")
        w = max(8, self.winfo_width())
        h = max(20, self.winfo_height())
        if self._hover or self._dragging:
            draw_rounded_rect(self, 1, 2, w - 1, h - 2, r=4, fill=THEME["bg_app"], outline="")
        y1, y2, _, _, _ = self._thumb_coords()
        color = THEME["text_secondary"] if self._dragging else ("#9BA6B8" if self._hover else THEME["border_strong"])
        draw_rounded_rect(self, 2, y1, w - 2, y2, r=3, fill=color, outline="")

    def _on_press(self, event):
        if self._lo <= 0.001 and self._hi >= 0.999:
            return
        y1, y2, pad, usable, thumb_h = self._thumb_coords()
        if y1 <= event.y <= y2:
            self._dragging = True
            self._drag_offset = event.y - y1
            self._draw()
        elif self.command:
            span = self._hi - self._lo
            avail = max(1.0, usable - thumb_h)
            target_y = event.y - thumb_h / 2
            frac = max(0.0, min(1.0, (target_y - pad) / avail))
            self.command("moveto", frac * (1.0 - span))

    def _on_drag(self, event):
        if not self._dragging or not self.command:
            return
        _, _, pad, usable, thumb_h = self._thumb_coords()
        span = self._hi - self._lo
        avail = max(1.0, usable - thumb_h)
        new_y1 = event.y - self._drag_offset
        frac = max(0.0, min(1.0, (new_y1 - pad) / avail))
        self.command("moveto", frac * (1.0 - span))

    def _on_release(self, _event):
        if self._dragging:
            self._dragging = False
            self._draw()


class RoundedSelect(tk.Canvas):
    """Modern rounded dropdown select with smooth floating popup menu."""

    def __init__(self, parent, textvariable=None, values=(), width=170, height=36,
                 radius=10, bg_parent=None, field_bg=None, on_change=None):
        bg_parent = bg_parent or parent.cget("bg")
        field_bg = field_bg or THEME["input_bg"]
        self._init_w = width
        self._init_h = height
        super().__init__(parent, width=width, height=height, bg=bg_parent,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.var = textvariable or tk.StringVar()
        self._values = list(values)
        self.radius = radius
        self.field_bg = field_bg
        self.on_change = on_change
        self._hover = False
        self._popup = None

        self.var.trace_add("write", lambda *_: self._draw())
        self.bind("<Configure>", lambda e: self._draw())
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<Button-1>", lambda e: self._toggle())

    def __setitem__(self, key, value):
        if key == "values":
            self.configure_values(value)
        else:
            super().__setitem__(key, value)

    def __getitem__(self, key):
        if key == "values":
            return self._values
        return super().__getitem__(key)

    def configure_values(self, values):
        self._values = list(values)
        self._draw()

    def _set_hover(self, state):
        self._hover = state
        self._draw()

    def _draw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 20:
            w = self._init_w
        if h <= 16:
            h = self._init_h
        is_open = self._popup is not None and self._popup.winfo_exists()
        outline = THEME["primary"] if is_open else (THEME["navy"] if self._hover else THEME["border_strong"])
        bw = 2 if is_open else 1
        draw_rounded_rect(self, 1, 1, w - 1, h - 1, r=self.radius,
                          fill=self.field_bg, outline=outline, width=bw)

        txt = self.var.get() or ""
        max_chars = max(6, int((w - 38) / 7))
        if len(txt) > max_chars:
            txt = txt[: max_chars - 1] + "…"
        self.create_text(12, h / 2, text=txt, anchor="w",
                         fill=THEME["text"] if txt else THEME["text_muted"], font=font(10))
        self.create_text(w - 14, h / 2, text="▾", anchor="center",
                         fill=THEME["primary"] if is_open else THEME["text_muted"], font=font(10, "bold"))

    def _toggle(self):
        if self._popup is not None and self._popup.winfo_exists():
            self._close()
            return
        if not self._values:
            return
        self._open()

    def _close(self):
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.destroy()
        self._popup = None
        self._draw()

    def _open(self):
        top = self.winfo_toplevel()
        popup = tk.Toplevel(top)
        popup.overrideredirect(True)
        popup.configure(bg=THEME["border_strong"])
        self._popup = popup
        self._draw()

        w = max(self.winfo_width(), self._init_w)
        row_h = 32
        vis_rows = min(8, len(self._values))
        pop_h = vis_rows * row_h + 10

        rx = self.winfo_rootx()
        ry = self.winfo_rooty() + self.winfo_height() + 4
        sh = self.winfo_screenheight()
        if ry + pop_h > sh - 20:
            ry = max(10, self.winfo_rooty() - pop_h - 4)
        popup.geometry(f"{w}x{pop_h}+{rx}+{ry}")

        box = tk.Frame(popup, bg=THEME["bg_card"], bd=0)
        box.pack(fill="both", expand=True, padx=1, pady=1)

        cv = tk.Canvas(box, bg=THEME["bg_card"], highlightthickness=0, bd=0, yscrollincrement=2)
        cv._scrollable_canvas = True
        sb = ModernScrollbar(box, command=cv.yview, bg_parent=THEME["bg_card"], width=9)
        cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", padx=(0, 2), pady=4)
        cv.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)

        list_fr = tk.Frame(cv, bg=THEME["bg_card"])
        win_id = cv.create_window((0, 0), window=list_fr, anchor="nw")
        list_fr.bind("<Configure>", lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.bind("<Configure>", lambda e: cv.itemconfigure(win_id, width=e.width))

        current = self.var.get()
        for val in self._values:
            selected = val == current
            bg_item = THEME["primary_soft"] if selected else THEME["bg_card"]
            fg_item = THEME["primary"] if selected else THEME["text"]
            lbl = tk.Label(
                list_fr, text=("✓  " if selected else "    ") + str(val),
                bg=bg_item, fg=fg_item,
                font=font(10, "bold" if selected else "normal"),
                anchor="w", padx=8, pady=6, cursor="hand2",
            )
            lbl.pack(fill="x")
            lbl.bind("<Enter>", lambda e, w=lbl, s=selected: w.configure(
                bg=THEME["primary_soft"] if s else THEME["bg_subtle"]))
            lbl.bind("<Leave>", lambda e, w=lbl, s=selected: w.configure(
                bg=THEME["primary_soft"] if s else THEME["bg_card"]))
            lbl.bind("<Button-1>", lambda e, v=val: self._pick(v))

        popup.bind("<Escape>", lambda e: self._close())
        popup.bind("<FocusOut>", self._on_focus_out)
        popup.focus_set()

    def _on_focus_out(self, _event):
        if self._popup is not None and self._popup.winfo_exists():
            # Delay slightly so click inside popup registers before close
            self.after(80, self._check_focus)

    def _check_focus(self):
        if self._popup is None or not self._popup.winfo_exists():
            return
        focused = self.winfo_toplevel().focus_get()
        if focused is None or (focused != self._popup and str(focused).startswith(str(self._popup)) is False):
            self._close()

    def _pick(self, value):
        self.var.set(value)
        self._close()
        self.event_generate("<<ComboboxSelected>>")
        if self.on_change:
            self.on_change(value)


class ScrollablePage(tk.Frame):
    """Smooth touchpad & touchscreen-scrollable page container with ModernScrollbar."""

    def __init__(self, parent, bg=None):
        bg = bg or THEME["bg_app"]
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, yscrollincrement=2)
        self.canvas._scrollable_canvas = True
        self.vbar = ModernScrollbar(self, command=self.canvas.yview, bg_parent=bg, width=10)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.vbar.pack(side="right", fill="y", padx=(0, 4), pady=6)
        self.canvas.pack(side="left", fill="both", expand=True)

        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win_id, width=e.width))


class RoundedTable(tk.Canvas):
    """Rounded bordered container that makes Treeview tables stand out cleanly."""

    def __init__(self, parent, *, bg_parent=None, radius=12, border_color=None,
                 fill_color=None, init_height=220):
        bg_parent = bg_parent or parent.cget("bg")
        border_color = border_color or THEME["border"]
        fill_color = fill_color or THEME["bg_card"]
        super().__init__(parent, bg=bg_parent, height=init_height, highlightthickness=0, bd=0)
        self.radius = radius
        self.border_color = border_color
        self.fill_color = fill_color
        self.inner = tk.Frame(self, bg=fill_color, bd=0, highlightthickness=0)
        self._win_id = self.create_window(0, 0, window=self.inner, anchor="nw")
        self.bind("<Configure>", self._on_resize)

    def _on_resize(self, event):
        w, h = event.width, event.height
        if w < 20 or h < 20:
            return
        self.delete("tbl_bg")
        draw_rounded_rect(self, 1, 1, w - 1, h - 1, r=self.radius,
                          fill=self.fill_color, outline=self.border_color, width=1, tags="tbl_bg")
        self.tag_lower("tbl_bg")
        pad = 6
        self.coords(self._win_id, pad, pad)
        self.itemconfigure(self._win_id, width=max(10, w - pad * 2), height=max(10, h - pad * 2))


def install_touch_and_wheel_scroll(root):
    """Enable precision touchpad scrolling and touchscreen drag-to-scroll app-wide."""
    wheel_acc = {}
    drag_state = {"target": None, "kind": None, "start_y": 0, "last_y": 0, "active": False}

    def _can_scroll(widget):
        try:
            lo, hi = widget.yview()
            return lo > 0.001 or hi < 0.999
        except Exception:
            return False

    def _find_wheel_target(w):
        cur = w
        while cur is not None:
            if isinstance(cur, (ttk.Treeview, tk.Text, tk.Listbox)) and _can_scroll(cur):
                return cur, "rows"
            if isinstance(cur, tk.Canvas) and getattr(cur, "_scrollable_canvas", False) and _can_scroll(cur):
                return cur, "canvas"
            cur = getattr(cur, "master", None)
        return None, None

    def _on_mousewheel(event):
        try:
            under = root.winfo_containing(event.x_root, event.y_root)
        except Exception:
            under = event.widget
        target, kind = _find_wheel_target(under or event.widget)
        if target is None:
            return
        if kind == "canvas":
            # Smooth pixel scrolling (yscrollincrement=2): works great on precision touchpads
            acc = wheel_acc.get(target, 0.0) + (-event.delta * 0.45)
            steps = int(acc)
            wheel_acc[target] = acc - steps
            if steps != 0:
                target.yview_scroll(steps, "units")
        else:
            acc = wheel_acc.get(target, 0.0) + (-event.delta / 40.0)
            steps = int(acc)
            wheel_acc[target] = acc - steps
            if steps != 0:
                target.yview_scroll(steps, "units")

    def _find_touch_target(w):
        # Never hijack drag from interactive inputs/buttons/scrollbars
        if isinstance(w, (tk.Entry, ttk.Entry, ttk.Combobox, ttk.Checkbutton,
                          RoundedButton, RoundedEntry, RoundedSelect, ModernScrollbar)):
            return None, None
        cur = w
        while cur is not None:
            if isinstance(cur, (RoundedButton, RoundedEntry, RoundedSelect, ModernScrollbar)):
                return None, None
            if isinstance(cur, ttk.Treeview) and _can_scroll(cur):
                return cur, "rows"
            if isinstance(cur, tk.Canvas) and getattr(cur, "_scrollable_canvas", False) and _can_scroll(cur):
                return cur, "canvas"
            cur = getattr(cur, "master", None)
        return None, None

    def _on_press(event):
        target, kind = _find_touch_target(event.widget)
        drag_state.update(target=target, kind=kind, start_y=event.y_root, last_y=event.y_root, active=False)

    def _on_motion(event):
        target = drag_state["target"]
        if target is None or not target.winfo_exists():
            return
        if not drag_state["active"]:
            if abs(event.y_root - drag_state["start_y"]) < 10:
                return
            drag_state["active"] = True
            drag_state["last_y"] = event.y_root
            return
        dy = drag_state["last_y"] - event.y_root
        drag_state["last_y"] = event.y_root
        if drag_state["kind"] == "canvas":
            steps = int(round(dy / 2.0))
            if steps != 0:
                target.yview_scroll(steps, "units")
        else:
            steps = int(dy / 18.0)
            if steps != 0:
                target.yview_scroll(steps, "units")

    def _on_release(_event):
        drag_state.update(target=None, kind=None, active=False)

    root.bind_all("<MouseWheel>", _on_mousewheel, add="+")
    root.bind_all("<ButtonPress-1>", _on_press, add="+")
    root.bind_all("<B1-Motion>", _on_motion, add="+")
    root.bind_all("<ButtonRelease-1>", _on_release, add="+")
