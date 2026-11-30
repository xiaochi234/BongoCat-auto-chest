# -*- coding: utf-8 -*-
"""Bongo Cat 宝箱自动领取：模板识别 + 独立冷却 + 防待机。仅支持 Windows。"""
import ctypes
import ctypes.wintypes as wt
import json
import logging
import os
import shutil
import sys
import time

import cv2
import numpy as np
from PIL import ImageGrab

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, "_MEIPASS", BASE_DIR)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = BASE_DIR

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32


def resource_path(rel):
    local = os.path.join(BASE_DIR, rel)
    if os.path.exists(local):
        return local
    bundled = os.path.join(BUNDLE_DIR, rel)
    return bundled if os.path.exists(bundled) else local


class RECT(ctypes.Structure):
    _fields_ = [("left", wt.LONG), ("top", wt.LONG), ("right", wt.LONG), ("bottom", wt.LONG)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                 ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                 ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("mi", MOUSEINPUT)]


def apply_dpi_awareness():
    for api in (lambda: ctypes.windll.shcore.SetProcessDpiAwarenessContext(-4),
                lambda: ctypes.windll.shcore.SetProcessDpiAwareness(2),
                user32.SetProcessDPIAware):
        try:
            api()
            return
        except Exception:
            pass


def load_config():
    local = os.path.join(BASE_DIR, "config.json")
    if not os.path.exists(local):
        bundled = os.path.join(BUNDLE_DIR, "config.json")
        if os.path.exists(bundled):
            shutil.copyfile(bundled, local)
    with open(local, encoding="utf-8") as f:
        return json.load(f)


def setup_logging(cfg):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[logging.FileHandler(os.path.join(BASE_DIR, cfg["log_file"]), encoding="utf-8"),
                  logging.StreamHandler(sys.stdout)],
        force=True,
    )
    return logging.getLogger("bongo")


def get_process_name(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)
    if not h:
        return ""
    try:
        buf, size = ctypes.create_unicode_buffer(260), wt.DWORD(260)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value)
        return ""
    finally:
        kernel32.CloseHandle(h)


def find_game_window(cfg):
    proc_want = (cfg.get("window_process_name") or "").lower()
    title_want = (cfg.get("window_title_keyword") or "").lower()
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def enum_cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if not n:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        title = buf.value
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        proc = get_process_name(pid.value)
        if title and (not proc_want or proc.lower() == proc_want) \
                and (not title_want or title_want in title.lower()):
            r = RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            found.append((hwnd, (r.left, r.top, r.right, r.bottom), title, proc))
        return True

    user32.EnumWindows(enum_cb, 0)
    return found[0] if found else None


def grab_region(rect):
    try:
        img = ImageGrab.grab(bbox=rect, all_screens=True) if rect else ImageGrab.grab(all_screens=True)
        return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    except Exception:
        return None


def load_templates(template_dir):
    templates = []
    if not os.path.isdir(template_dir):
        return templates
    for name in sorted(os.listdir(template_dir)):
        if name.lower().endswith((".png", ".jpg", ".jpeg")):
            img = cv2.imread(os.path.join(template_dir, name), cv2.IMREAD_GRAYSCALE)
            if img is not None and img.size:
                templates.append((name, img))
    return templates


def match_best(gray, tpl):
    res = cv2.matchTemplate(gray, tpl, cv2.TM_CCOEFF_NORMED)
    _, val, _, loc = cv2.minMaxLoc(res)
    h, w = tpl.shape
    return val, loc[0] + w // 2, loc[1] + h // 2


def click(x, y, duration_ms=80):
    logger = logging.getLogger("bongo")
    user32.SetCursorPos(x, y)
    time.sleep(0.03)
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    if pt.x != x or pt.y != y:
        logger.warning("指针回读 (%d,%d) 与目标 (%d,%d) 不一致", pt.x, pt.y, x, y)
    down = INPUT(0, MOUSEINPUT(0, 0, 0, 0x0002, 0, None))
    up = INPUT(0, MOUSEINPUT(0, 0, 0, 0x0004, 0, None))
    user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
    time.sleep(duration_ms / 1000)
    user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))


def nudge_mouse(px):
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    user32.SetCursorPos(pt.x + px, pt.y)
    time.sleep(0.05)
    user32.SetCursorPos(pt.x, pt.y)


def set_keepawake():
    # ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED | ES_AWAYMODE_REQUIRED
    kernel32.SetThreadExecutionState(0x80000043)


def clear_keepawake():
    kernel32.SetThreadExecutionState(0x80000000)  # ES_CONTINUOUS


def esc_pressed():
    return bool(user32.GetAsyncKeyState(0x1B) & 0x8000)


def main():
    apply_dpi_awareness()
    cfg = load_config()
    log = setup_logging(cfg)

    templates = load_templates(resource_path(cfg["template_dir"]))
    if not templates and BUNDLE_DIR != BASE_DIR:
        templates = load_templates(os.path.join(BUNDLE_DIR, cfg["template_dir"]))
    if not templates:
        log.warning("templates 目录下没有模板图，请先按 README 截取宝箱图片")

    keep = cfg["keep_awake"]
    if keep.get("enabled", True):
        set_keepawake()

    cooldown = cfg["cooldown_seconds"]
    scan_interval = cfg["scan_interval_seconds"]
    threshold = cfg["match_threshold"]
    verify_sec = cfg["verify_after_click_seconds"]
    dedupe_px = cfg.get("dedupe_px", 25)
    template_map = dict(templates)

    last_claim = {name: 0.0 for name, _ in templates}
    fail_count = {name: 0 for name, _ in templates}
    last_nudge = time.time()
    clicks_done = 0

    log.info("=" * 50)
    log.info("Bongo Cat 宝箱自动点击已启动，按 Esc 退出")
    try:
        scale = ctypes.windll.shcore.GetScaleFactorForDevice(0)
    except Exception:
        scale = 100
    log.info("屏幕 %dx%d，缩放 %d%%",
             user32.GetSystemMetrics(0), user32.GetSystemMetrics(1), scale)
    log.info("冷却时长 %s 秒，扫描间隔 %s 秒，匹配阈值 %.2f，模板数 %d",
             cooldown, scan_interval, threshold, len(templates))

    try:
        while True:
            if esc_pressed():
                log.info("收到退出指令，停止运行")
                break

            now = time.time()
            if keep.get("enabled", True) and keep.get("nudge_mouse", True) \
                    and now - last_nudge >= keep.get("interval_seconds", 60):
                nudge_mouse(keep.get("mouse_nudge_px", 1))
                last_nudge = now

            cooling = [(n, cooldown - (now - t)) for n, t in last_claim.items()
                       if cooldown - (now - t) > 0]
            if cooling and len(cooling) == len(last_claim):
                log.info("全部冷却中：%s",
                         "，".join("%s 剩余 %.0f 分钟" % (n, r / 60) for n, r in cooling))
                time.sleep(scan_interval)
                continue

            win = find_game_window(cfg)
            rect = win[1] if win else None
            if win:
                log.debug("命中窗口：%s (%s) %s", win[2], win[3], rect)
            elif cfg.get("fallback_fullscreen", True):
                log.debug("未定位到游戏窗口，改用全屏扫描")

            frame = grab_region(rect)
            if frame is None:
                log.warning("截图失败，%s 秒后重试", scan_interval)
                time.sleep(scan_interval)
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            ox, oy = (rect[0], rect[1]) if rect else (0, 0)

            candidates, weak = [], []
            for name, tpl in templates:
                if cooldown - (now - last_claim.get(name, 0.0)) > 0:
                    continue
                th, tw = tpl.shape
                if gray.shape[0] < th or gray.shape[1] < tw:
                    continue
                val, cx, cy = match_best(gray, tpl)
                cy -= th // 5
                (candidates if val >= threshold else weak).append((val, name, cx, cy))

            candidates.sort(key=lambda c: c[0], reverse=True)
            targets = []
            for val, name, cx, cy in candidates:
                if not any(abs(cx - tx) <= dedupe_px and abs(cy - ty) <= dedupe_px
                           for _, _, tx, ty in targets):
                    targets.append((val, name, cx, cy))

            if not targets:
                if weak:
                    log.info("未发现宝箱（最高匹配度 %.2f < %.2f）",
                             max(w[0] for w in weak), threshold)
                else:
                    log.info("未发现宝箱")
                time.sleep(scan_interval)
                continue

            val, name, cx, cy = targets[0]
            x, y = ox + cx, oy + cy
            log.info("发现宝箱【%s】匹配度 %.2f，点击 (%d, %d)", name, val, x, y)
            click(x, y, cfg["click"].get("duration_ms", 80))

            time.sleep(verify_sec)
            frame2 = grab_region(rect)
            success = False
            if frame2 is not None:
                gray2 = cv2.cvtColor(frame2, cv2.COLOR_BGR2GRAY)
                tpl = template_map[name]
                th, tw = tpl.shape
                if gray2.shape[0] >= th and gray2.shape[1] >= tw:
                    success = match_best(gray2, tpl)[0] < threshold

            if success:
                last_claim[name] = time.time()
                fail_count[name] = 0
                clicks_done += 1
                log.info("【%s】已消失，领取成功（累计 %d 次）", name, clicks_done)
                if len(targets) > 1:
                    log.info("本轮还有其他宝箱，稍后继续扫描领取")
            else:
                fail_count[name] += 1
                if fail_count[name] >= 5:
                    last_claim[name] = time.time()
                    log.warning("【%s】连续 %d 次未点中，暂停该宝箱 30 分钟，避免反复误点",
                                name, fail_count[name])
                else:
                    log.warning("【%s】点击后仍在或无法确认，不进入冷却，下一轮重试（连续 %d 次）",
                                name, fail_count[name])

            time.sleep(scan_interval)
    finally:
        clear_keepawake()
        log.info("已退出，系统待机恢复默认设置")


if __name__ == "__main__":
    main()
