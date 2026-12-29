"""Visible 2D board recognition for Chess.com and Lichess."""

import ctypes
import re
import time
from pathlib import Path

import cv2
import numpy as np
import win32api
import win32gui
import win32process

from .paths import MODELS
from .reader import Vision

SITES = ("Chess.com", "Lichess")
BROWSERS = {
    "brave.exe",
    "chrome.exe",
    "msedge.exe",
    "firefox.exe",
    "opera.exe",
    "vivaldi.exe",
    "chromium.exe",
}


def site_of(hwnd):
    title = win32gui.GetWindowText(hwnd).casefold()
    if re.search(r"\blichess\b", title):
        return "Lichess"
    if re.search(r"\bchess\.com\b", title):
        return "Chess.com"


def browser(site=None):
    found = []

    def visit(h, _):
        if not win32gui.IsWindowVisible(h) or win32gui.IsIconic(h):
            return
        name = site_of(h)
        if not name or (site and site != name):
            return
        if win32gui.GetWindow(h, 4) or min(win32gui.GetClientRect(h)[2:]) < 320:
            return
        try:
            pid = win32process.GetWindowThreadProcessId(h)[1]
            proc = win32api.OpenProcess(0x1000, False, pid)
            buf = ctypes.create_unicode_buffer(2048)
            size = ctypes.c_ulong(2048)
            if (
                ctypes.windll.kernel32.QueryFullProcessImageNameW(
                    int(proc), 0, buf, ctypes.byref(size)
                )
                and Path(buf.value).name.lower() in BROWSERS
            ):
                found.append(h)
            proc.Close()
        except Exception:
            pass

    win32gui.EnumWindows(visit, None)
    return found[0] if found else None


def lines(v, limit):
    # Grid boundaries appear as seven equally spaced long edges.
    peaks = np.flatnonzero((v > limit * 0.085) & (v >= np.roll(v, -1)) & (v >= np.roll(v, 1)))
    peaks = peaks[np.argsort(v[peaks])[-55:]]
    a, b = np.meshgrid(peaks, peaks)
    step = (b - a) / 6
    ok = (step >= 31) & (step <= limit / 8 + 0.5) & (a >= step - 1) & (b + step <= len(v) + 1)
    start = a[ok] - step[ok]
    unit = step[ok]
    if not len(unit):
        return []
    idx = np.rint(start[:, None] + unit[:, None] * np.arange(1, 8)).astype(int)
    power = np.maximum.reduce([v[idx + i] for i in (-1, 0, 1)])
    weight = np.minimum(power, unit[:, None] * 8).sum(1)
    weight[(power > unit[:, None] * 2.1).sum(1) < 6] = 0
    return [
        (int(round(start[i])), round(unit[i] * 8), weight[i])
        for i in np.argsort(weight)[-15:]
        if weight[i] > 0
    ]


def verify(frame, rect):
    x, y, s = rect
    h, w = frame.shape[:2]
    if x < 0 or y < 0 or x + s > w or y + s > h or s < 248:
        return False
    # Sample away from pieces and from rank/file labels.
    p = (np.arange(8) + 0.927) * s / 8
    q = (np.arange(8) + 0.335) * s / 8
    sample = frame[y + q.astype(int)[:, None], x + p.astype(int), :3].astype(float)
    mask = np.indices((8, 8)).sum(0) % 2 == 0
    light = np.median(sample[mask], axis=0)
    dark = np.median(sample[~mask], axis=0)
    diff = light - dark
    if np.linalg.norm(diff) < 30:
        return False
    match = np.linalg.norm(sample - np.where(mask[:, :, None], light, dark), axis=2) < 36
    if match.sum() < 50 or min(match.sum(0).min(), match.sum(1).min()) < 3:
        return False
    edge = np.rint(np.arange(1, 8) * s / 8).astype(int)
    a = frame[y + q.astype(int)[:, None], x + edge - 2, :3].astype(float)
    b = frame[y + q.astype(int)[:, None], x + edge + 1, :3].astype(float)
    c = frame[y + edge[:, None] - 2, x + p.astype(int), :3].astype(float)
    d = frame[y + edge[:, None] + 1, x + p.astype(int), :3].astype(float)
    return (
        min((np.linalg.norm(a - b, axis=2) > 28).sum(), (np.linalg.norm(c - d, axis=2) > 28).sum())
        >= 34
    )


def locate(im):
    gray = cv2.cvtColor(im, cv2.COLOR_BGRA2GRAY)
    limit = min(gray.shape)
    vx = np.r_[0, (cv2.absdiff(gray[:, 1:], gray[:, :-1]) > 17).sum(0)]
    vy = np.r_[0, (cv2.absdiff(gray[1:], gray[:-1]) > 17).sum(1)]
    xs = lines(vx, limit)
    ys = lines(vy, limit)
    candidates = [
        (a + b, x, y, round((sx + sy) / 2))
        for x, sx, a in xs
        for y, sy, b in ys
        if abs(sx - sy) <= 3
    ]
    for _, x, y, s in sorted(candidates, reverse=True):
        if verify(im, (x, y, s)):
            return (x, y, s)


class BrowserVision(Vision):
    def __init__(self, site):
        super().__init__()
        self.site = site
        self.path = MODELS / ("lichess.npz" if site == "Lichess" else "chesscom.npz")
        if self.path.exists():
            self.refs = np.load(self.path)["refs"]
            self.sq = (self.refs**2).sum(1)
        self.next_scan = 0

    def crop(self, frame, client=None):
        if not self.last_rect or not verify(frame, self.last_rect):
            if time.monotonic() < self.next_scan:
                return
            self.last_rect = locate(frame)
            self.next_scan = time.monotonic() + 0.32
        if self.last_rect:
            x, y, s = self.last_rect
            return frame[y : y + s, x : x + s, :3]
