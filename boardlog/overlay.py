"""A non-activating Windows overlay. It receives no mouse or keyboard input."""

import ctypes
import os
from ctypes import wintypes

import cv2
import numpy as np
import win32api
import win32con as wc
import win32gui as gui
import win32process


def square_center(square, black, side):
    if black:
        square = 63 - square
    return np.array([square % 8 + 0.5, 7.5 - square // 8]) * side / 8


def arrow_pixels(move, black, side, ends=None):
    unit = side / 8
    if ends is None:
        start = square_center(move.from_square, black, side)
        end = square_center(move.to_square, black, side)
    else:
        start, end = ends.copy()
    base = np.floor(np.minimum(start, end) - unit * 0.37).astype(int)
    width, height = np.ceil(np.maximum(start, end) - base + unit * 0.37).astype(int)
    start -= base
    end -= base
    direction = (end - start) / np.linalg.norm(end - start)
    normal = np.array([-direction[1], direction[0]])
    shaft = end - direction * unit * 0.32
    origin = start + direction * unit * 0.12
    pts = np.array(
        [
            origin + normal * unit * 0.065,
            shaft + normal * unit * 0.065,
            shaft + normal * unit * 0.185,
            end,
            shaft - normal * unit * 0.185,
            shaft - normal * unit * 0.065,
            origin - normal * unit * 0.065,
        ]
    )
    pts = np.rint(pts * 3).astype(np.int32)
    center = tuple(np.rint(start * 3).astype(int))
    pixels = np.zeros((height * 3, width * 3, 4), np.uint8)
    # Premultiplied BGRA, with an outline visible on either square color.
    ink = (53, 34, 14, 245)
    gold = (47, 185, 246, 246)
    rim = max(3, round(unit * 0.125))
    cv2.polylines(pixels, [pts], True, ink, rim)
    cv2.circle(pixels, center, round(unit * 0.39), ink, round(unit * 0.18) + rim)
    cv2.fillPoly(pixels, [pts], gold)
    cv2.circle(pixels, center, round(unit * 0.39), gold, round(unit * 0.18))
    return (
        int(base[0]),
        int(base[1]),
        cv2.resize(pixels, (int(width), int(height)), interpolation=cv2.INTER_AREA),
    )


def frame_origin(hwnd, w, h):
    left, top, right, bottom = gui.GetWindowRect(hwnd)
    rect = wintypes.RECT()
    if (
        ctypes.windll.dwmapi.DwmGetWindowAttribute(
            wintypes.HWND(hwnd), 9, ctypes.byref(rect), ctypes.sizeof(rect)
        )
        == 0
    ):
        if abs(rect.right - rect.left - w) <= 2 and abs(rect.bottom - rect.top - h) <= 2:
            return rect.left, rect.top
    if gui.GetClientRect(hwnd)[2:] == (w, h):
        return gui.ClientToScreen(hwnd, (0, 0))
    return left + (right - left - w) // 2, top + (bottom - top - h) // 2


class Arrow:
    def __init__(self):
        cls = gui.WNDCLASS()
        cls.hInstance = win32api.GetModuleHandle(None)
        cls.lpszClassName = "BoardLogArrow" + str(os.getpid())
        cls.lpfnWndProc = {
            wc.WM_NCHITTEST: lambda *args: wc.HTTRANSPARENT,
            wc.WM_MOUSEACTIVATE: lambda *args: wc.MA_NOACTIVATE,
        }
        atom = gui.RegisterClass(cls)
        flags = (
            wc.WS_EX_LAYERED
            | wc.WS_EX_TRANSPARENT
            | wc.WS_EX_TOOLWINDOW
            | wc.WS_EX_NOACTIVATE
            | wc.WS_EX_TOPMOST
        )
        self.hwnd = gui.CreateWindowEx(
            flags, atom, "BoardLog arrow", wc.WS_POPUP, 0, 0, 1, 1, 0, 0, cls.hInstance, None
        )
        self.last = None
        self.error = False
        self.verified = False

    def hide(self):
        if self.last is not None:
            gui.ShowWindow(self.hwnd, wc.SW_HIDE)
            self.last = None

    def show(self, location, move, black):
        hwnd, w, h, layout = location
        ends = None
        if len(layout) == 4:
            points = np.float32(layout) * np.float32([w, h])
            transform = cv2.getPerspectiveTransform(
                np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]), points
            )
            unit = np.float32(
                [square_center(s, black, 1) for s in (move.from_square, move.to_square)]
            )
            ends = cv2.perspectiveTransform(unit[None, :, :], transform)[0].astype(float)
            side = round(np.sqrt(abs(cv2.contourArea(points))))
            x = y = 0
        else:
            x, y, side = layout
        if not gui.IsWindow(hwnd) or gui.IsIconic(hwnd) or not gui.IsWindowVisible(hwnd):
            return self.hide()
        fg = gui.GetForegroundWindow()
        if not fg or (fg != hwnd and win32process.GetWindowThreadProcessId(fg)[1] != os.getpid()):
            return self.hide()
        left, top = frame_origin(hwnd, w, h)
        x += left
        y += top
        if fg != hwnd:
            point = points.mean(0) if ends is not None else (side // 2, side // 2)
            hit = gui.WindowFromPoint((x + int(point[0]), y + int(point[1])))
            if hit != hwnd and gui.GetAncestor(hit, 2) != hwnd:
                return self.hide()
        key = (move, black, x, y, side, layout, w, h)
        if key == self.last:
            return
        dx, dy, img = arrow_pixels(move, black, side, ends)
        height, width = img.shape[:2]
        dc = gui.CreateCompatibleDC(0)
        bitmap = None
        old = None
        try:
            make = ctypes.windll.gdi32.CreateBitmap
            make.restype = wintypes.HBITMAP
            bitmap = make(width, height, 1, 32, ctypes.c_void_p(img.ctypes.data))
            if not bitmap:
                raise ctypes.WinError()
            old = gui.SelectObject(dc, bitmap)
            gui.UpdateLayeredWindow(
                self.hwnd, 0, (x + dx, y + dy), (width, height), dc, (0, 0), 0, (0, 0, 255, 1), 2
            )
            gui.SetWindowPos(
                self.hwnd,
                wc.HWND_TOPMOST,
                0,
                0,
                0,
                0,
                wc.SWP_NOMOVE | wc.SWP_NOSIZE | wc.SWP_NOACTIVATE | wc.SWP_SHOWWINDOW,
            )
            self.last = key
            if not self.verified and fg == hwnd:
                # Check the opaque shaft without sending a click to the game.
                a, b = (
                    ends
                    if ends is not None
                    else [square_center(s, black, side) for s in (move.from_square, move.to_square)]
                )
                point = tuple(map(int, (a + b) * 0.5 + (x, y)))
                if gui.WindowFromPoint(point) == hwnd:
                    import logging

                    logging.getLogger("overlay").setLevel(logging.INFO)
                    logging.getLogger("overlay").info(
                        "Click-through verified for %s at %s, bounds %s",
                        move,
                        point,
                        gui.GetWindowRect(self.hwnd),
                    )
                    self.verified = True
        finally:
            if old:
                gui.SelectObject(dc, old)
            if bitmap:
                gui.DeleteObject(bitmap)
            gui.DeleteDC(dc)

    def close(self):
        gui.DestroyWindow(self.hwnd)
