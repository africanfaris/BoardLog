"""Calibrate an unfamiliar board from a single Roblox window frame."""

import tkinter as tk
from tkinter import messagebox

import chess
import cv2
import numpy as np
from PIL import Image, ImageTk

from .panelui import BG, GOLD, WHITE, Control, Switch, font, titlebar
from .paths import ROOT
from .reader import grid_for
from .robloxboard import SQUARE, selection, train, warp


def picker(root, frame, finish):
    top = tk.Toplevel(root)
    top.title("BoardLog   /   Roblox board")
    top.attributes("-topmost", True)
    top.configure(bg=BG)
    titlebar(top)
    top.resizable(False, False)
    h, w = frame.shape[:2]
    scale = min(1, (root.winfo_screenwidth() - 120) / w, (root.winfo_screenheight() - 245) / h)
    width, height = round(w * scale), round(h * scale)
    top.geometry("+35+40")
    msg = tk.StringVar()
    head = tk.Frame(top, bg=BG)
    head.pack(fill="x", padx=14, pady=10)
    tk.Label(head, text="Board setup", fg=GOLD, bg=BG, font=font(18, True)).pack(
        side="left", padx=(0, 20)
    )
    tk.Label(
        head,
        textvariable=msg,
        fg=WHITE,
        bg=BG,
        font=font(14, True),
        justify="left",
        wraplength=max(400, width - 200),
    ).pack(side="left")
    canvas = tk.Canvas(
        top, width=width, height=height, bg="black", bd=0, highlightthickness=0, cursor="crosshair"
    )
    canvas.pack()
    pic = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)).resize(
        (width, height), Image.Resampling.LANCZOS
    )
    canvas.photo = ImageTk.PhotoImage(pic)
    canvas.create_image(0, 0, image=canvas.photo, anchor="nw")
    points = []
    row = tk.Frame(top, bg=BG)
    row.pack(fill="x", padx=14, pady=12)
    learn = tk.BooleanVar(value=False)
    black = tk.BooleanVar(value=False)
    Switch(row, "Learn starting pieces", learn, 181).pack(side="left")
    Switch(row, "Black at bottom", black, 153).pack(side="left")
    actions = tk.Frame(top if width < 735 else row, bg=BG)
    if width < 735:
        actions.pack(pady=(0, 10))
    else:
        actions.pack(side="right")

    def draw():
        canvas.delete("grid")
        for i, (x, y) in enumerate(points):
            canvas.create_oval(
                x - 5, y - 5, x + 5, y + 5, fill="#ffcb59", outline="black", tags="grid"
            )
        if len(points) < 4:
            corner = ["top left", "top right", "bottom right", "bottom left"][len(points)]
            msg.set(
                "Click the "
                + corner
                + " outer corner of the 64 squares  ·  "
                + str(len(points) + 1)
                + " of 4"
            )
            if len(points) > 1:
                canvas.create_line(
                    *np.array(points).ravel().tolist(), fill="#ffcb59", width=2, tags="grid"
                )
        else:
            msg.set(
                "Check that the grid matches. Learn pieces only from the normal starting position."
            )
            M = cv2.getPerspectiveTransform(SQUARE, np.float32(points))
            for n in range(9):
                f = n / 8
                for a, b in [((0, f), (1, f)), ((f, 0), (f, 1))]:
                    line = cv2.perspectiveTransform(np.float32([[a, b]]), M).ravel().tolist()
                    canvas.create_line(
                        *line, fill="#ffcb59", width=2 if n in (0, 8) else 1, tags="grid"
                    )

    def click(event):
        if len(points) == 4:
            points.clear()
        points.append((event.x, event.y))
        draw()

    def undo(*_):
        if points:
            points.pop()
        draw()

    def end():
        top.destroy()
        finish()

    def auto():
        selection.change()
        end()

    def apply():
        if len(points) != 4:
            return
        polygon = np.float32(points)
        if (
            not cv2.isContourConvex(polygon)
            or cv2.contourArea(polygon, oriented=True) < (180 * scale) ** 2
        ):
            messagebox.showwarning(
                "Board",
                "Pick all four corners clockwise from the top left. Use a larger view if needed.",
                parent=top,
            )
            return
        norm = tuple((x / width, y / height) for x, y in points)
        refs = None
        if learn.get():
            try:
                refs = train(warp(frame, norm), grid_for(chess.Board(), black.get()))
                np.savez_compressed(ROOT / "custom.npz", refs=refs)
            except ValueError as exc:
                messagebox.showwarning("Learn pieces", str(exc), parent=top)
                return
        selection.change(norm, refs)
        end()

    for title, fn in [("Undo", undo), ("Auto detect", auto), ("Use board", apply)]:
        Control(
            actions,
            title,
            fn,
            110,
            36,
            kind={"Undo": "undo", "Auto detect": "sync", "Use board": "check"}[title],
            primary=fn == apply,
        ).pack(side="left", padx=4)
    canvas.bind("<Button-1>", click)
    canvas.bind("<Button-3>", undo)
    top.protocol("WM_DELETE_WINDOW", end)
    top.bind("<Escape>", lambda e: end())
    top.grab_set()
    draw()
