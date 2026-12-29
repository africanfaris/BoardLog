"""Select the Roblox player window and stream BGRA frames."""

import ctypes
from pathlib import Path

import win32api
import win32gui
import win32process
from windows_capture import WindowsCapture


def player():
    candidates = []

    def visit(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd) == "Roblox":
            try:
                pid = win32process.GetWindowThreadProcessId(hwnd)[1]
                handle = win32api.OpenProcess(0x1000, False, pid)
                name = ctypes.create_unicode_buffer(2048)
                size = ctypes.c_ulong(2048)
                if (
                    ctypes.windll.kernel32.QueryFullProcessImageNameW(
                        int(handle), 0, name, ctypes.byref(size)
                    )
                    and Path(name.value).name.lower() == "robloxplayerbeta.exe"
                ):
                    candidates.append(hwnd)
                handle.Close()
            except Exception:
                pass

    win32gui.EnumWindows(visit, None)
    return candidates[0] if len(candidates) == 1 else None


def stream(hwnd, receive):
    cap = WindowsCapture(cursor_capture=False, window_hwnd=hwnd, minimum_update_interval=70)

    @cap.event
    def on_frame_arrived(frame, control):
        if receive(frame.frame_buffer):
            control.stop()

    @cap.event
    def on_closed():
        pass

    return cap, cap.start_free_threaded()
