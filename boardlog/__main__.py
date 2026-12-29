"""Tk event loop and worker queues for capture and Stockfish analysis."""

import ctypes
import logging
import os
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox

import chess
import win32gui

from .boardpicker import picker
from .browserboard import BrowserVision, browser, site_of
from .capture import player, stream
from .game import GAMES, Recorder, engine, format_score, recommend
from .overlay import Arrow
from .panelui import (
    AMBER,
    BG,
    CARD,
    DIM,
    EDGE,
    GOLD,
    MINT,
    WHITE,
    Suggestion,
    Switch,
    control,
    font,
    icon,
    mark,
    plate,
    titlebar,
)
from .panelui import text as label
from .paths import ROOT
from .robloxboard import RobloxVision, selection

logging.basicConfig(
    filename=str(ROOT / "BoardLog.log"), level=logging.WARNING, format="%(asctime)s %(message)s"
)
ctypes.windll.user32.SetProcessDPIAware()
mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\BoardLogAlpha")
if ctypes.windll.kernel32.GetLastError() == 183:
    messagebox.showinfo("BoardLog", "BoardLog is already running. Check the taskbar.")
    sys.exit()


stopping = threading.Event()
paused = threading.Event()
messages = queue.Queue()
requests = queue.Queue()
source = "Roblox" if player() else ("Browser" if browser() else "Roblox")


def watch():
    while not stopping.is_set():
        mode = source
        hwnd = player() if mode == "Roblox" else browser()
        if not hwnd:
            messages.put(
                ("state", "Open Roblox Player" if mode == "Roblox" else "Open Chess.com or Lichess")
            )
            stopping.wait(0.45)
            continue
        site = site_of(hwnd) if mode == "Browser" else "Roblox"
        if not site:
            continue
        vision = BrowserVision(site) if mode == "Browser" else RobloxVision()

        def current():
            return (
                mode == source
                and win32gui.IsWindow(hwnd)
                and (mode == "Roblox" or site_of(hwnd) == site)
            )

        last = 0
        cached = None

        def receive(frame):
            nonlocal last, cached
            if stopping.is_set() or not current():
                return True
            if paused.is_set() or (mode == "Roblox" and time.monotonic() - last < 0.067):
                return False
            last = time.monotonic()
            try:
                if mode == "Roblox" and selection.request.is_set():
                    selection.request.clear()
                    messages.put(("select", frame.copy()))
                crop = vision.crop(frame, win32gui.GetClientRect(hwnd)[2:])
                grid = None if crop is None else vision.classify(crop)[0]
                if current():
                    box = vision.layout if mode == "Roblox" else vision.last_rect
                    cached = ("frame", (site, grid, (hwnd, frame.shape[1], frame.shape[0], box)))
                    messages.put(cached)
            except Exception:
                logging.exception("Frame")
                return True
            return False

        try:
            cap, control = stream(hwnd, receive)
            while not stopping.wait(0.16) and not control.is_finished() and current():
                if win32gui.IsIconic(hwnd):
                    messages.put(("state", "Restore the board window"))
                elif mode == "Browser":
                    if paused.is_set():
                        break
                    # The compositor sends frames on damage only. Keep the
                    # last board through idle periods and refresh the capture
                    # if the first board was still loading.
                    if time.monotonic() - last > 0.55 and (not cached or not cached[1][1]):
                        break
                    if cached and time.monotonic() - last > 0.12:
                        messages.put(cached)
            if not control.is_finished():
                control.stop()
        except Exception:
            messages.put(("state", "Retrying board capture"))
            logging.exception("Capture")
        if mode == "Browser":
            messages.put(("state", "Looking for a browser board"))
        while paused.is_set() and not stopping.wait(0.1):
            pass
        stopping.wait(0.1)


def analyse():
    e = None
    try:
        while not stopping.is_set():
            item = requests.get()
            if item is None:
                break
            owner, gen, board = item
            try:
                if e is None:
                    e = engine()
                score, move = recommend(e, board)
                messages.put(("score", (owner, gen, len(board.move_stack), score, move)))
            except Exception:
                logging.exception("Stockfish")
                messages.put(("score", (owner, gen, len(board.move_stack), None, None)))
                if e:
                    e.close()
                e = None
    finally:
        if e:
            try:
                e.quit()
            except Exception:
                e.close()


root = tk.Tk()
root.title("BoardLog")
root.configure(bg=BG)
root.resizable(False, False)
root.geometry(
    f"320x552+{max(0, root.winfo_screenwidth() - 360)}+{min(130, max(0, root.winfo_screenheight() - 645))}"
)
titlebar(root)
root.attributes("-topmost", True)
rec = Recorder()
arrow = Arrow()
location = bestmove = None
live = False
plate(root, 16, 14, 32, 32, GOLD, 8, art=mark)
label(root, "BoardLog", 57, 14, 21, WHITE, True)


def switch():
    global source, candidate, previous, location, bestmove
    source = "Browser" if source == "Roblox" else "Roblox"
    selection.request.clear()
    choose.config(state="normal" if source == "Roblox" else "disabled")
    sourcebutton.config(text=source + "  ⇄")
    candidate = previous = location = bestmove = None
    arrow.hide()
    state("Finding " + source + " board…")
    clear_panel()


sourcebutton = control(root, source + "  ⇄", switch, 204, 14, 100, 32, "swap")
status = label(root, "Starting capture…", 16, 50, 13, MINT, True, width=291)
enabled = tk.BooleanVar(value=True)
bestbox = Suggestion(root, enabled, 288)
label(root, "LAST MOVE", 20, 182, 11, DIM, True)
label(root, "WHITE EVAL", 181, 182, 11, DIM, True)
lastmove = label(root, "—", 19, 199, 20, WHITE, True, width=138)
scorebox = label(root, "…", 180, 199, 20, MINT, True, width=128)
tk.Frame(root, bg=EDGE).place(x=157, y=186, width=1, height=37)
history = plate(root, 16, 239, 288, 171, CARD, 12, EDGE)
history.create_line(1, 33, 287, 33, fill=EDGE)
label(history, "#", 17, 8, 12, DIM, True, CARD)
history.create_image(69, 17, image=icon("white", WHITE, 15))
history.create_image(185, 17, image=icon("black", DIM, 15))
white = label(history, "White", 82, 7, 13, DIM, True, CARD)
black = label(history, "Black", 198, 7, 13, DIM, True, CARD)
moves = tk.Text(
    history,
    bg=CARD,
    fg=WHITE,
    bd=0,
    font=font(14, mono=True),
    selectbackground="#394E66",
    cursor="arrow",
    highlightthickness=0,
    spacing1=3,
    spacing3=4,
    wrap="none",
    tabs=("54", "170"),
    padx=12,
    pady=0,
)
moves.place(x=7, y=37, width=274, height=127)
moves.tag_config("muted", foreground=DIM)
moves.tag_config("me", foreground=MINT)
moves.tag_config("recent", background="#273340")
moves.tag_config("empty", foreground=DIM, font=font(13), justify="center", spacing1=36)
moves.insert("end", "Waiting for a move…", "empty")
moves.configure(state="disabled")
tk.Label(root, image=icon("pulse", MINT, 16), bg=BG, bd=0).place(x=17, y=422)
label(root, "Stockfish 19", 39, 421, 12, WHITE, True)
foot = label(root, "Waiting for board", 126, 421, 12, DIM, width=177, align="e")


def clear_panel():
    global rec
    rec = Recorder()
    bestbox.config(text="—")
    lastmove.config(text="—")
    scorebox.config(text="…")
    moves.config(state="normal")
    moves.delete("1.0", "end")
    moves.insert("end", "Waiting for a move…", "empty")
    moves.config(state="disabled")
    white.config(fg=DIM)
    black.config(fg=DIM)
    foot.config(text="Waiting for board")


def state(msg, ok=False):
    global live
    live = ok
    status.configure(text=("●  " if ok else "○  ") + msg, fg=MINT if ok else AMBER)


def hint():
    ready = (
        live
        and candidate
        and previous == candidate
        and stable >= 2
        and not paused.is_set()
        and time.monotonic() - seen < 0.7
    )
    move = None
    if not ready:
        text = "—"
    elif rec.board.is_game_over():
        text = "Game over"
    elif rec.board.turn == rec.black and not analysis_view():
        text = "Opponent’s turn"
    elif bestmove is None:
        text = "Offline" if scorebox["text"] == "Offline" else "Thinking…"
    else:
        move = bestmove
        text = chess.square_name(move.from_square) + " → " + chess.square_name(move.to_square)
        if move.promotion:
            text += " = " + chess.piece_symbol(move.promotion).upper()
        text += "   " + rec.board.san(move)
    if bestbox["text"] != text:
        bestbox.config(text=text)
    if move and enabled.get() and location:
        arrow.show(location, move, rec.black)
    else:
        arrow.hide()


def analysis_view():
    if source != "Browser" or not location:
        return False
    title = win32gui.GetWindowText(location[0]).casefold()
    return any(word in title for word in ("analysis", "analyse", "análisis", "analisi", "study"))


def refresh():
    global bestmove
    bestmove = None
    arrow.hide()
    white.config(fg=MINT if not rec.black else DIM)
    black.config(fg=MINT if rec.black else DIM)
    moves.config(state="normal")
    moves.delete("1.0", "end")
    if not rec.events:
        moves.insert("end", "Waiting for a move…", "empty")
    for i, (n, turn, san, uci) in enumerate(rec.events):
        if turn or i == 0:
            moves.insert("end", ("\n" if i else "") + str(n) + ".\t", "muted")
        if not turn:
            moves.insert("end", "\t")
        moves.insert("end", san, "me" if turn != rec.black else "other")
    if rec.events:
        moves.tag_add("recent", "end-1c linestart", "end")
    moves.config(state="disabled")
    moves.see("end-1c")
    if rec.events:
        n, turn, san, uci = rec.events[-1]
        lastmove.config(text=uci[:2] + " → " + uci[2:])
        foot.config(
            text="PGN saved  ·  "
            + str(len(rec.events))
            + (" ply" if len(rec.events) == 1 else " plies")
        )
    else:
        lastmove.config(text="—")
        foot.config(text="Auto-save on first move")
    scorebox.config(text="…")
    requests.put((rec, rec.generation, rec.board.copy()))


def toggle():
    global previous, candidate
    if paused.is_set():
        paused.clear()
        previous = candidate = None
        pause.config(text="Pause")
        state("Reading board…")
    else:
        paused.set()
        pause.config(text="Resume")
        state("Paused")


def open_games():
    rec.folder.mkdir(exist_ok=True, parents=True)
    os.startfile(str(rec.folder))


def sync():
    global previous
    if not candidate or paused.is_set() or time.monotonic() - seen > 1.5:
        messagebox.showinfo("Sync", "Resume tracking with the chessboard visible.", parent=root)
        return
    captured = candidate
    dlg = tk.Toplevel(root)
    dlg.title("Sync position")
    dlg.transient(root)
    dlg.configure(bg=BG)
    dlg.geometry(
        f"320x249+{min(root.winfo_x(), root.winfo_screenwidth() - 330)}+{root.winfo_y() + 75}"
    )
    dlg.resizable(False, False)
    titlebar(dlg)
    dlg.grab_set()
    label(dlg, "Sync position", 18, 14, 21, WHITE, True)
    label(
        dlg,
        "A new log starts from this position. Earlier\nmoves stay saved. Castling and en passant\nrights are unknown.",
        18,
        51,
        13,
        DIM,
        False,
        justify="left",
    )
    bottom = tk.BooleanVar(
        value=rec.black
        if rec.black is not None
        else sum(c.islower() for c in captured[32:]) > sum(c.isupper() for c in captured[32:])
    )
    Switch(dlg, "I play Black", bottom, 150).place(x=18, y=117)
    label(dlg, "Whose turn is it?", 18, 160, 14, WHITE, True)

    def use(turn):
        global previous
        if captured == candidate and rec.attach(captured, turn, bottom.get()):
            previous = None
            refresh()
            dlg.destroy()
        else:
            messagebox.showwarning(
                "Sync", "Position changed or invalid. Check the board and side.", parent=dlg
            )

    control(dlg, "White to move", lambda: use(True), 18, 193, 137, 38, "white", True)
    control(dlg, "Black to move", lambda: use(False), 165, 193, 137, 38, "black")


pause = control(root, "Pause", toggle, 16, 451, 96, 38, "pause")
control(root, "Sync", sync, 120, 451, 84, 38, "sync")
control(root, "Games", open_games, 212, 451, 92, 38, "folder")


def request_board():
    if paused.is_set():
        toggle()
    if not player():
        state("Open Roblox Player")
        return
    selection.request.set()
    state("Reading Roblox window…")


def selection_done():
    global candidate, previous
    candidate = previous = None
    paused.clear()
    choose.config(text="Board setup   ·   " + ("Manual" if selection.params else "Auto"))
    state("Reading Roblox board…")


choose = control(root, "Board setup   ·   Auto", request_board, 16, 497, 288, 38, "board")
choose.config(state="normal" if source == "Roblox" else "disabled")
candidate = previous = None
seen = 0
stable = 0


def tick():
    global candidate, previous, seen, stable, location, bestmove, rec
    try:
        while not messages.empty():
            kind, data = messages.get_nowait()
            if kind == "select":
                if source == "Roblox":
                    paused.set()
                    arrow.hide()
                    state("Selecting board…")
                    picker(root, data, selection_done)
                continue
            if kind == "score":
                owner, gen, count, score, move = data
                if rec is owner and gen == rec.generation:
                    if count == len(rec.events):
                        bestmove = move
                        scorebox.config(text=format_score(score) if score else "Offline")
                    if count and score and rec.path:
                        rec.scores[count] = score
                        rec.save()
                continue
            if paused.is_set():
                continue
            if kind == "state":
                state(data)
                previous = candidate = None
                continue
            site, data, frame_location = data
            if (source == "Roblox") != (site == "Roblox"):
                continue
            if rec.site != site:
                clear_panel()
                rec = Recorder(GAMES / site, site) if site != "Roblox" else Recorder()
                candidate = previous = bestmove = None
                state("Reading " + site + "…")
                arrow.hide()
            location = frame_location
            seen = time.monotonic()
            if data != candidate:
                candidate = data
                stable = 1
                continue
            stable += 1
            if not data:
                if stable > 3:
                    state("Waiting for the chessboard")
                    previous = None
                continue
            if previous == data or stable < 2:
                continue
            arrow.hide()
            previous = data
            old = (rec.generation, len(rec.events), rec.black)
            result = rec.update(data)
            if result == "live":
                outcome = rec.board.outcome()
                state(
                    "Game over   " + outcome.result()
                    if outcome
                    else site + "   ·   " + ("White" if rec.board.turn else "Black") + " to move",
                    True,
                )
                if old != (rec.generation, len(rec.events), rec.black):
                    refresh()
            elif result == "attach":
                state("Midgame   ·   Click Sync to start")
            else:
                state("Position unclear   ·   Check or Sync")
        if not paused.is_set() and previous and time.monotonic() - seen > 2:
            state("Waiting for the board")
            previous = None
    except Exception:
        logging.exception("Update")
        state("Update failed   ·   Check BoardLog.log")
    try:
        hint()
        arrow.error = False
    except Exception:
        arrow.hide()
        if not arrow.error:
            logging.exception("Arrow")
        arrow.error = True
        if enabled.get():
            enabled.set(False)
            foot.config(text="Arrow error · See log")
    root.after(45, tick)


def close():
    stopping.set()
    requests.put(None)
    arrow.close()
    root.destroy()


def run():
    root.protocol("WM_DELETE_WINDOW", close)
    workers = [threading.Thread(target=f, daemon=True) for f in (watch, analyse)]
    for worker in workers:
        worker.start()
    tick()
    root.mainloop()
    for worker in workers:
        worker.join(1)


if __name__ == "__main__":
    run()
