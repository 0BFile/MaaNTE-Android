"""Shared input helpers.

Input classification used across the Android port:

* point / absolute target (OCR box, Click target, Alt+Click) -> tap:
  :func:`click_rect` / :func:`click_rect_multiple`.
* camera / view relative movement (dx, dy) -> one-finger drag:
  :func:`look_relative` (Android, contact 7 at (640,360)).
* drag / scroll / slider -> ``post_swipe`` or the ``android_scroll`` action.
* long press -> ``post_touch_down``, sleep(duration), ``post_touch_up``.

Never send a point move as a camera drag, and never send a camera move as a
tap: the mobile client ignores mouse movement but reacts to both taps and
drags differently.
"""

import cv2
import json
import math
import random
import sys
import time
import numpy as np


def load_params(custom_action_param) -> dict:
    """兼容 None / dict / JSON 字符串（含 "null"、"{}"）的 custom_action_param 解析。

    统一收敛为 dict：无论 MaaFramework 传入的是 None、dict、JSON 字符串
    还是非法字符串，返回值永远是 dict，下游 .get() 不会崩溃。
    """
    if not custom_action_param:
        return {}
    if isinstance(custom_action_param, dict):
        return custom_action_param
    try:
        params = json.loads(custom_action_param)
    except Exception:
        return {}
    return params if isinstance(params, dict) else {}


def get_image(controller):
    job = controller.post_screencap()
    job.wait()
    img = controller.cached_image
    return img


# Dedicated contact for point taps.  Contact 0 is the joystick, 1-4 are the
# rhythm lanes, 5-6 fishing, 7 camera look, 8-15 keyboard taps.  Contact 4 is
# only used by rhythm lane 3, which never runs at the same time as a UI tap.
TAP_CONTACT = 4

# Human-like tap rate limit: minimum interval >= 0.1s and average movement
# speed <= 1500 px/s between consecutive taps (prevents fast large jumps).
MIN_TAP_INTERVAL_SEC = 0.1
MAX_TAP_SPEED_PX_PER_SEC = 1500.0
_last_tap_monotonic = 0.0
_last_tap_pos = None


def wait_tap_interval(x=None, y=None) -> None:
    """Enforce human-like 0.1s + 1500px/s speed limit before a tap at (x, y)."""
    global _last_tap_monotonic, _last_tap_pos
    required = MIN_TAP_INTERVAL_SEC
    if x is not None and y is not None and _last_tap_pos is not None:
        dist = math.hypot(x - _last_tap_pos[0], y - _last_tap_pos[1])
        required = max(required, dist / MAX_TAP_SPEED_PX_PER_SEC)
    elapsed = time.monotonic() - _last_tap_monotonic
    if elapsed < required:
        time.sleep(required - elapsed)
    _last_tap_monotonic = time.monotonic()
    _last_tap_pos = (x, y) if x is not None and y is not None else None


def random_point_in_ellipse(rect):
    """圆/椭圆类随机取点：距离与角度分开随机。

    设外接矩形宽 a、高 b（rect 的 w、h），取 r ∈ [0, 1)，
    由 1/a + 1/b = r/d 得 d = r / (1/a + 1/b)；
    角度 theta ∈ [0, 2π) 独立随机，
    point = (cx + d*cos(theta), cy + d*sin(theta))。
    """
    x, y, w, h = [float(v) for v in rect]
    if w <= 1 or h <= 1:
        return int(round(x + w / 2.0)), int(round(y + h / 2.0))
    a = w - 1.0
    b = h - 1.0
    cx = x + a / 2.0
    cy = y + b / 2.0
    r = random.random()
    d = r / (1.0 / a + 1.0 / b)
    theta = random.uniform(0.0, 2.0 * math.pi)
    px = int(round(cx + d * math.cos(theta)))
    py = int(round(cy + d * math.sin(theta)))
    return px, py


def click_point(controller, cx, cy, delay=0.001):
    cx = int(round(cx))
    cy = int(round(cy))
    wait_tap_interval(cx, cy)
    if sys.platform == "android":
        # Point tap: do not use contact 0 (joystick) and do not send a relative
        # move.  The down/up pair under its own contact keeps taps independent
        # from a held joystick or camera drag.
        controller.post_touch_down(cx, cy, TAP_CONTACT).wait()
        time.sleep(delay)
        controller.post_touch_up(TAP_CONTACT).wait()
        return
    controller.post_touch_move(cx, cy).wait()  # 先移动鼠标位置到目标点，再执行点击
    time.sleep(delay)
    controller.post_touch_down(cx, cy).wait()
    time.sleep(delay)
    controller.post_touch_up().wait()


def click_rect(controller, rect, delay=0.001):
    """点击 rect 中心（MaaFW 流水线 Click 对矩形目标自带随机，这里只给自定义动作使用）。"""
    x, y, w, h = rect
    cx = x + w // 2
    cy = y + h // 2
    click_point(controller, cx, cy, delay)


def look_relative(controller, dx: int, dy: int, steps: int = 16,
                  duration: float = 0.25, contact: int = 7) -> None:
    """Rotate the camera.

    Desktop: relative mouse move, exactly as the Windows pipeline expects.
    Android: the mobile client has no mouse-look, so drag a finger across the
    centre of the screen.  Contact 7 is reserved for the camera so it can run
    while the joystick (contact 0) or fishing A/D (5/6) is held.
    """
    if sys.platform != "android":
        controller.post_relative_move(int(dx), int(dy)).wait()
        return
    if dx == 0 and dy == 0:
        return
    steps = max(1, int(steps))
    x0, y0 = 640, 360
    controller.post_touch_down(x0, y0, contact).wait()
    time.sleep(0.03)
    for i in range(1, steps + 1):
        x = max(0, min(1279, x0 + int(round(dx * i / steps))))
        y = max(0, min(719, y0 + int(round(dy * i / steps))))
        controller.post_touch_move(x, y, contact).wait()
        time.sleep(duration / steps)
    controller.post_touch_up(contact).wait()


def click_rect_multiple(controller, rect, repeat=3):
    """点击多次以确保可靠性（Android 仍走独立触点；受 0.1s 全局点击间隔限制）"""
    x, y, w, h = rect
    cx = x + w // 2
    cy = y + h // 2
    for _ in range(repeat):
        click_point(controller, cx, cy, 0.05)


def match_template_in_region(
    img, region, template, min_similarity=0.8, green_mask=False
):
    if img is None or not isinstance(img, np.ndarray):
        return False, 0.0, 0, 0

    x1, y1, w, h = region
    x2, y2 = x1 + w, y1 + h

    h, w = img.shape[:2]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)

    if x2 <= x1 or y2 <= y1:
        return False, 0.0, 0, 0

    roi = img[y1:y2, x1:x2]

    if len(roi.shape) == 3 and roi.shape[2] == 4:
        roi = cv2.cvtColor(roi, cv2.COLOR_BGRA2BGR)

    if green_mask:
        lower_green = np.array([0, 255, 0], dtype=np.uint8)
        upper_green = np.array([0, 255, 0], dtype=np.uint8)
        mask = cv2.bitwise_not(cv2.inRange(template, lower_green, upper_green))
        res = cv2.matchTemplate(roi, template, cv2.TM_CCOEFF_NORMED, mask=mask)

    else:
        res = cv2.matchTemplate(roi, template, cv2.TM_CCOEFF_NORMED)

    res = np.nan_to_num(res, nan=-1.0, posinf=-1.0, neginf=-1.0)
    res[(res < -1e-6) | (res > 1.0 + 1e-6)] = -1.0
    np.clip(res, 0.0, 1.0, out=res)
    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)

    if max_val >= min_similarity:
        return True, max_val, x1 + max_loc[0], y1 + max_loc[1]
    return False, max_val, 0, 0
