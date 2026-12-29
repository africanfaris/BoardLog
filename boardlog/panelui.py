"""BoardLog's presentation only. All callbacks belong to the host app."""

import ctypes
import functools
import tkinter as tk
import tkinter.font as tkfont

from PIL import Image, ImageDraw, ImageFont, ImageTk

BG = "#101319"
CARD = "#191E27"
EDGE = "#2A313D"
WHITE = "#F2F4F8"
DIM = "#A7B1C1"
MINT = "#75E0BA"
AMBER = "#FFCE78"
GOLD = "#FFD17C"
INK = "#241D12"
S = 4


def font(size, bold=False, mono=False):
    return ("Cascadia Mono" if mono else ("Segoe UI Semibold" if bold else "Segoe UI"), -size)


def text(
    p,
    t,
    x,
    y,
    size=13,
    color=WHITE,
    bold=False,
    bg=None,
    width=None,
    align="w",
    mono=False,
    justify="left",
):
    obj = tk.Label(
        p,
        text=t,
        fg=color,
        bg=bg or p["bg"],
        borderwidth=0,
        highlightthickness=0,
        padx=0,
        pady=0,
        anchor=align,
        justify=justify,
        font=font(size, bold, mono),
    )
    obj.place(x=x, y=y, width=width)
    return obj


def scale(a):
    return tuple(round(n * S) for n in a)


def finish(img):
    return ImageTk.PhotoImage(
        img.resize((img.width // S, img.height // S), Image.Resampling.LANCZOS)
    )


def surface(w, h, c, r=10, edge=None):
    img = Image.new("RGBA", (w * S, h * S))
    ImageDraw.Draw(img).rounded_rectangle(
        (0, 0, w * S - 1, h * S - 1), radius=S * r, fill=c, outline=edge, width=S
    )
    return img


def horse(img, box, fill):
    # Use the system chess glyph as a typographic mark.
    x, y, w, h = scale(box)
    face = ImageFont.truetype("seguisym.ttf", 4 * h)
    left, top, right, bottom = face.getbbox("♞")
    mask = Image.new("L", (right - left, bottom - top))
    ImageDraw.Draw(mask).text((-left, -top), "♞", fill=255, font=face)
    mask = mask.crop(mask.getbbox()).resize((w, h), Image.Resampling.LANCZOS)
    img.paste(fill, (x, y, x + w, y + h), mask)


@functools.lru_cache(maxsize=24)
def icon(kind, color=WHITE, size=18):
    img = Image.new("RGBA", (18 * S, 18 * S))
    d = ImageDraw.Draw(img)

    def line(*p):
        d.line(scale(p), fill=color, width=6, joint="curve")

    def rect(p, r=1, solid=False):
        d.rounded_rectangle(scale(p), r * S, outline=color, width=6, fill=color if solid else None)

    if kind == "pause":
        rect((4, 3, 7, 15), 1, True)
        rect((11, 3, 14, 15), 1, True)
    elif kind == "play":
        d.polygon(scale((4, 2, 15, 9, 4, 16)), fill=color)
    elif kind == "swap":
        line(2, 6, 15, 6, 12, 3)
        line(16, 12, 3, 12, 6, 15)
    elif kind == "sync":
        d.arc(scale((2, 2, 16, 16)), 201, 342, fill=color, width=6)
        d.arc(scale((2, 2, 16, 16)), 21, 162, fill=color, width=6)
        line(11, 7, 16, 7, 16, 2)
        line(7, 11, 2, 11, 2, 16)
    elif kind == "folder":
        line(2, 7, 2, 4, 3, 3, 7, 3, 9, 5, 15, 5, 16, 6, 16, 8)
        line(2, 7, 16, 7, 15, 14, 14, 15, 3, 15, 2, 14, 2, 7)
    elif kind == "board":
        for x in (2, 16):
            for y in (2, 16):
                line(x, 6 if y == 2 else 12, x, y, 6 if x == 2 else 12, y)
        rect((6, 6, 12, 12), 1, True)
    elif kind == "next":
        line(7, 4, 12, 9, 7, 14)
    elif kind == "pulse":
        line(1, 10, 5, 10, 8, 3, 11, 15, 13, 9, 17, 9)
    elif kind == "undo":
        line(7, 3, 2, 8, 7, 13)
        line(2, 8, 13, 8, 15, 10, 15, 15)
    elif kind == "check":
        line(2, 9, 7, 14, 16, 4)
    elif kind == "dot":
        d.ellipse(scale((4, 4, 14, 14)), fill=color)
    elif kind in ("white", "black"):
        d.ellipse(
            scale((6, 1, 12, 7)), outline=color, width=5, fill=color if kind == "white" else None
        )
        line(7, 7, 6, 11, 3, 14, 3, 16, 15, 16, 15, 14, 12, 11, 11, 7, 7, 7)
        if kind == "white":
            d.polygon(scale((7, 7, 6, 11, 3, 14, 3, 16, 15, 16, 15, 14, 12, 11, 11, 7)), fill=color)
    return ImageTk.PhotoImage(img.resize((size, size), Image.Resampling.LANCZOS))


def plate(parent, x, y, w, h, color=CARD, r=11, edge=None, art=None):
    v = tk.Canvas(parent, width=w, height=h, bg=parent["bg"], bd=0, highlightthickness=0)
    v.place(x=x, y=y)
    img = surface(w, h, color, r, edge)
    if art:
        art(img)
    v.photo = finish(img)
    v.create_image(0, 0, anchor="nw", image=v.photo)
    return v


def mark(img):
    horse(img, (5, 4, 21, 23), INK)


def titlebar(win):
    # Keep Windows' native move, minimize, and close controls.
    img = surface(32, 32, GOLD, 8)
    mark(img)
    win.logo = finish(img)
    win.iconphoto(True, win.logo)

    def dark():
        try:
            hwnd = ctypes.c_void_p(ctypes.windll.user32.GetParent(win.winfo_id()))
            for attr, val in ((20, 1), (35, 0x191310), (36, 0xC1B1A7)):
                n = ctypes.c_int(val)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(n), 4)
        except (AttributeError, OSError):
            pass

    win.after_idle(dark)
    win.after(125, dark)


class Control(tk.Canvas):
    def __init__(self, parent, title, fn, w, h=36, kind="", primary=False):
        super().__init__(
            parent,
            width=w,
            height=h,
            bd=0,
            highlightthickness=0,
            bg=parent["bg"],
            cursor="hand2",
            takefocus=True,
        )
        self.w, self.h, self.t, self.fn, self.kind, self.primary = w, h, title, fn, kind, primary
        self.over = self.pressed = self.focused = self.disabled = False
        self.bind("<Enter>", lambda e: self.update_style(over=True))
        self.bind("<Leave>", lambda e: self.update_style(over=False, pressed=False))
        self.bind("<ButtonPress-1>", lambda e: self.update_style(pressed=True))
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<FocusIn>", lambda e: self.update_style(focused=True))
        self.bind("<FocusOut>", lambda e: self.update_style(focused=False))
        for key in ("<space>", "<Return>"):
            self.bind(key, lambda e: self.invoke())
        self.paint()

    def update_style(self, **states):
        vars(self).update(states)
        self.paint()

    def invoke(self):
        if not self.disabled:
            self.fn()

    def release(self, e):
        good = self.pressed and 0 <= e.x < self.w and 0 <= e.y < self.h
        self.update_style(pressed=False)
        if good:
            self.invoke()

    def config(self, **kw):
        if "text" in kw:
            self.t = kw.pop("text")
        if "state" in kw:
            self.disabled = kw.pop("state") == "disabled"
        super().configure(cursor="arrow" if self.disabled else "hand2", **kw)
        self.paint()

    def paint(self):
        self.delete("all")
        w, h = self.w, self.h
        muted = self.disabled
        kind = "play" if self.t == "Resume" else self.kind
        bg = (
            "#15191F"
            if muted
            else "#343D4B"
            if self.pressed
            else "#2A333F"
            if self.over
            else "#1D232D"
        )
        if self.primary:
            bg = "#F3BB60" if self.pressed else "#FFDC98" if self.over else GOLD
        fg = "#788293" if muted else INK if self.primary else WHITE
        edge = (
            GOLD if self.focused else (None if self.primary else "#242A32" if muted else "#323B48")
        )
        self.img = finish(surface(w, h, bg, 9, edge))
        self.create_image(0, 0, image=self.img, anchor="nw")
        y = h // 2 + int(self.pressed)
        title = self.t.replace("⇄", "").strip()
        typeface = font(13, True)
        color = fg if muted or self.primary else "#C1CBD9"
        if kind == "board":
            self.create_image(20, y, image=icon(kind, color, 16))
            self.create_text(36, y, text="Board setup", font=typeface, anchor="w", fill=fg)
            self.create_text(
                w - 32, y, text=title.split("·")[-1].strip(), font=font(12), fill=color, anchor="e"
            )
            self.create_image(w - 17, y, image=icon("next", color, 13))
        elif kind == "swap":
            self.create_text(13, y, text=title, font=typeface, anchor="w", fill=fg)
            self.create_image(w - 17, y, image=icon("swap", color, 16))
        else:
            tw = tkfont.Font(font=typeface).measure(title)
            left = (w - tw - (21 if kind else 0)) // 2
            if kind:
                self.create_image(left + 7, y, image=icon(kind, color, 15))
                left += 21
            self.create_text(left, y, text=title, font=typeface, fill=fg, anchor="w")


def control(parent, title, fn, x, y, w, h=36, kind="", primary=False):
    b = Control(parent, title, fn, w, h, kind, primary)
    b.place(x=x, y=y)
    return b


class Switch(tk.Canvas):
    def __init__(self, parent, title, var, width=82, hero=False):
        self.title, self.var, self.hero, self.w = title, var, hero, width
        super().__init__(
            parent,
            width=width,
            height=28,
            bg=GOLD if hero else parent["bg"],
            cursor="hand2",
            takefocus=True,
            bd=0,
            highlightthickness=0,
        )
        self.focused = False
        for seq in ("<Button-1>", "<space>", "<Return>"):
            self.bind(seq, lambda e: self.var.set(not self.var.get()))
        self.bind("<FocusIn>", lambda e: self.paint(True))
        self.bind("<FocusOut>", lambda e: self.paint(False))
        self.trace = var.trace_add("write", lambda *args: self.paint())
        self.bind("<Destroy>", lambda e: var.trace_remove("write", self.trace))
        self.paint()

    def paint(self, focus=None):
        if focus is not None:
            self.focused = focus
        self.delete("all")
        on = self.var.get()
        color = INK if self.hero else WHITE
        track = (INK if on else "#B28D51") if self.hero else (GOLD if on else "#3A4351")
        img = surface(32, 18, track, 9)
        x = 16 if on else 3
        ImageDraw.Draw(img).ellipse(
            scale((x, 3, x + 12, 15)), fill=GOLD if self.hero else (INK if on else WHITE)
        )
        self.track = finish(img)
        self.create_image(self.w - 17 if self.hero else 17, 14, image=self.track)
        self.create_text(
            1 if self.hero else 43,
            14,
            anchor="w",
            font=font(12 if self.hero else 13, True),
            fill=color,
            text=self.title,
        )
        if self.focused:
            self.create_line(0, 26, self.w, 26, fill=color)


class Suggestion:
    def __init__(self, parent, var, width):
        self.title = ""
        self.w = width
        self.bg = plate(parent, 16, 78, width, 90, GOLD, 13)
        self.bg.create_text(
            14, 22, text="BEST MOVE", font=font(11, True), fill="#65502D", anchor="w"
        )
        self.switch = Switch(self.bg, "Arrow", var, hero=True)
        self.switch.place(x=width - 96, y=8)
        self.config(text="—")

    def __getitem__(self, k):
        return self.title

    def config(self, text):
        self.title = text
        p = self.bg
        p.delete("value")
        left, _, san = text.partition("   ")

        def put(x, y, t, size, anchor="w", fg=INK):
            p.create_text(x, y, text=t, fill=fg, font=font(size, True), anchor=anchor, tags="value")

        if san:
            src, _, dst = left.partition(" → ")
            put(14, 57, src, 30)
            p.create_line(
                58,
                59,
                86,
                59,
                width=2,
                fill="#71552C",
                arrow="last",
                arrowshape=(8, 9, 5),
                tags="value",
            )
            put(96, 57, dst, 25 if len(dst) > 2 else 30)
            size = 18
            while size > 12 and tkfont.Font(font=font(size, True)).measure(san) > (
                83 if len(dst) > 2 else 115
            ):
                size -= 1
            put(self.w - 15, 59, san, size, "e", "#594223")
        else:
            put(14, 57, text, 23 if len(text) > 1 else 28)
