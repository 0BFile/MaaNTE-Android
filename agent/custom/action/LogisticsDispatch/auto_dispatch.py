"""物流派遣：按订单星数从高到低自动派司机。

界面特征（1280x720 虚拟屏，Android 同城派送地图）：
* 左侧「今日派送」列表可上下滚动，每行一张订单卡片；
* 卡片内固定位置有 5 颗星：黄色为已点亮星数，灰色为未点亮；
* 已派遣/已完成订单在卡片右侧有头像和绿色倒计时/已完成文字；
  未派遣订单右侧为空；
* 点订单行 -> 切「派遣司机」页签 -> 点右上角「+」选司机（默认选中第一名
  空闲司机）-> 点右下角「派遣」；
* 同时派遣数量满时点「派遣」会出现「同时派遣数量已达上限」提示；
* 列表里没有未派遣订单时，尝试点左下角「刷新」。
"""

from __future__ import annotations

import hashlib
import time

import cv2
import numpy as np

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context
from utils.logger import logger
from utils.maafocus import PrintT

from ..Common.utils import click_rect, get_image

# 1280x720 同城派送地图布局
LIST_GRAY_X0, LIST_GRAY_X1 = 58, 332
LIST_GRAY_Y0, LIST_GRAY_Y1 = 114, 538
ROW_CENTER_X = 170
STAR_OFFSET_Y = 55  # 行顶 -> 星星中心 y
SIG_X0, SIG_X1 = 70, 305
SIG_DY0, SIG_DY1 = 5, 45  # 行顶 -> 识别签名裁剪
DISPATCH_TAB = (1125, 50)
DRIVER_PLUS = (1183, 118)
DISPATCH_BUTTON = (1045, 625)
REFRESH_BUTTON = (195, 568)
MAP_CLOSE_X = (1219, 44)
LIMIT_TOAST_NODE = "LogisticsDispatchLimitToast"
DRIVER_PICKER_NODE = "LogisticsDispatchDriverPickerOpen"
REFRESH_AVAILABLE_NODE = "LogisticsDispatchRefreshAvailable"


def _tap(controller, x: int, y: int) -> None:
    click_rect(controller, [x - 1, y - 1, 2, 2], 0.005)


def _swipe(controller, x1: int, y1: int, x2: int, y2: int, duration: int = 600) -> None:
    controller.post_swipe(x1, y1, x2, y2, duration).wait()
    time.sleep(0.55)


def _list_gray(img) -> np.ndarray:
    crop = img[LIST_GRAY_Y0:LIST_GRAY_Y1, LIST_GRAY_X0:LIST_GRAY_X1]
    return cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)


def _changed(a: np.ndarray, b: np.ndarray) -> bool:
    if a.shape != b.shape:
        return True
    diff = cv2.absdiff(a, b)
    return int(np.count_nonzero(diff > 15)) > 300


def _timer_green(rgb: np.ndarray, star_y: int) -> float:
    y0 = max(0, star_y - 10)
    y1 = min(720, star_y + 8)
    if y1 <= y0:
        return 0.0
    roi = rgb[y0:y1, 252:330].astype(int)
    if roi.size == 0:
        return 0.0
    g, r, b = roi[:, :, 1], roi[:, :, 0], roi[:, :, 2]
    return float(((g > 100) & (g > r + 25) & (g > b + 5)).mean())


def _find_rows(img) -> list[dict]:
    """识别列表里完整可见的订单行。

    返回元素: {star_y, stars, dispatchable, sig}
    """
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    r = rgb[:, :, 0].astype(int)
    g = rgb[:, :, 1].astype(int)
    b = rgb[:, :, 2].astype(int)
    yellow = ((r > 170) & (g > 110) & (b < 100)).astype(np.uint8)
    zone = np.zeros_like(yellow)
    zone[108:545, 108:248] = yellow[108:545, 108:248]
    n, _labels, stats, cents = cv2.connectedComponentsWithStats(zone, 8)
    comps = []
    for i in range(1, n):
        _x, _y, w, h, area = stats[i]
        if 40 <= area <= 160 and 8 <= w <= 18 and 8 <= h <= 18:
            comps.append((float(cents[i][0]), float(cents[i][1])))
    comps.sort(key=lambda c: c[1])
    bands: list[dict] = []
    for cx, cy in comps:
        if bands and abs(cy - bands[-1]["y"]) < 14:
            bands[-1]["pts"].append((cx, cy))
            bands[-1]["y"] = sum(p[1] for p in bands[-1]["pts"]) / len(bands[-1]["pts"])
        else:
            bands.append({"y": cy, "pts": [(cx, cy)]})

    rows = []
    for band in bands:
        sy = int(round(band["y"]))
        # 只处理完整可见的行：行顶 = sy - 55，行底 = sy + 22
        if sy < 167 or sy > 518:
            continue
        stars = len(band["pts"])
        if stars < 1 or stars > 5:
            continue
        top = sy - STAR_OFFSET_Y
        sig = img[top + SIG_DY0 : top + SIG_DY1, SIG_X0:SIG_X1].copy()
        if sig.shape[0] <= 0 or sig.shape[1] <= 0:
            continue
        rows.append(
            {
                "star_y": sy,
                "stars": stars,
                "dispatchable": _timer_green(rgb, sy) < 0.01,
                "sig": sig,
            }
        )
    return rows


def _scroll_to_top(controller, img):
    for _ in range(8):
        before = _list_gray(img)
        _swipe(controller, 170, 170, 170, 440, 500)
        img = get_image(controller)
        if not _changed(before, _list_gray(img)):
            break
    return img


def _locate_signature(img, sig):
    search = img[110:540, 60:320]
    if search.shape[0] < sig.shape[0] or search.shape[1] < sig.shape[1]:
        return None
    res = cv2.matchTemplate(search, sig, cv2.TM_CCOEFF_NORMED)
    _mn, mx, _mnl, loc = cv2.minMaxLoc(res)
    if mx < 0.80:
        return None
    # loc 对应 sig 左上角；sig 左上角 = 行顶 + SIG_DY0
    row_top = 110 + loc[1] - SIG_DY0
    return float(mx), 60 + loc[0], row_top


def _scroll_find_order(controller, sig):
    img = _scroll_to_top(controller, get_image(controller))
    for _ in range(10):
        found = _locate_signature(img, sig)
        if found is not None:
            return img, found
        before = _list_gray(img)
        _swipe(controller, 170, 490, 170, 300, 700)
        img2 = get_image(controller)
        if not _changed(before, _list_gray(img2)):
            found = _locate_signature(img2, sig)
            return (img2, found) if found is not None else (None, None)
        img = img2
    return None, None


def _row_selected(img, row_top: int) -> bool:
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    r = rgb[:, :, 0].astype(int)
    g = rgb[:, :, 1].astype(int)
    b = rgb[:, :, 2].astype(int)
    pink = (r > 195) & (g < 115) & (b > 85) & (b < 185)
    # 只检查本行卡片顶部边框，避免相邻行的底边框误判
    y0 = max(0, row_top)
    y1 = min(720, row_top + 8)
    if y1 <= y0:
        return False
    return int(pink[y0:y1, 62:316].sum()) > 150


def _scan_best_order(controller, context, round_no: int):
    PrintT(context, "logistics.dispatch_scan", round_no)
    img = _scroll_to_top(controller, get_image(controller))
    best = None
    for _ in range(10):
        for row in _find_rows(img):
            if not row["dispatchable"]:
                continue
            if best is None or row["stars"] > best["stars"]:
                best = {
                    "stars": row["stars"],
                    "sig": row["sig"].copy(),
                }
        before = _list_gray(img)
        _swipe(controller, 170, 490, 170, 300, 700)
        img2 = get_image(controller)
        if not _changed(before, _list_gray(img2)):
            break
        img = img2
    return best


@AgentServer.custom_action("logistics_auto_dispatch")
class LogisticsAutoDispatch(CustomAction):
    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        controller = context.tasker.controller
        attempted: set[str] = set()
        refreshed = 0
        successful = 0

        for round_no in range(1, 13):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)

            best = _scan_best_order(controller, context, round_no)
            if best is None:
                img = get_image(controller)
                refresh = context.run_recognition(REFRESH_AVAILABLE_NODE, img)
                if refresh and refresh.hit and refreshed < 2:
                    PrintT(context, "logistics.dispatch_refresh")
                    _tap(controller, *REFRESH_BUTTON)
                    time.sleep(2.0)
                    refreshed += 1
                    continue
                break

            sig = best["sig"]
            key = hashlib.md5(sig.tobytes()).hexdigest()
            if key in attempted:
                logger.warning(
                    "logistics_auto_dispatch: order still dispatchable after dispatch, stop"
                )
                break
            attempted.add(key)

            PrintT(context, "logistics.dispatch_pick", best["stars"])
            img, found = _scroll_find_order(controller, sig)
            if found is None:
                logger.warning("logistics_auto_dispatch: best order not found while scrolling")
                break
            _score, _mx, row_top = found

            # 选中订单
            _tap(controller, ROW_CENTER_X, row_top + 38)
            time.sleep(0.8)
            img = get_image(controller)
            if not _row_selected(img, row_top):
                _tap(controller, ROW_CENTER_X, row_top + 38)
                time.sleep(0.8)
                img = get_image(controller)
                if not _row_selected(img, row_top):
                    logger.warning("logistics_auto_dispatch: failed to select order row")
                    break

            # 切到派遣司机页签并打开司机选择
            _tap(controller, *DISPATCH_TAB)
            time.sleep(0.8)
            _tap(controller, *DRIVER_PLUS)
            time.sleep(1.0)
            img = get_image(controller)
            picker = context.run_recognition(DRIVER_PICKER_NODE, img)
            if not (picker and picker.hit):
                _tap(controller, *DRIVER_PLUS)
                time.sleep(1.0)
                img = get_image(controller)
                picker = context.run_recognition(DRIVER_PICKER_NODE, img)
                if not (picker and picker.hit):
                    logger.warning("logistics_auto_dispatch: driver picker did not open")
                    break

            # 点派遣；检查是否出现同时派遣上限提示
            _tap(controller, *DISPATCH_BUTTON)
            time.sleep(0.9)
            img = get_image(controller)
            toast = context.run_recognition(LIMIT_TOAST_NODE, img)
            if toast and toast.hit:
                PrintT(context, "logistics.dispatch_limit")
                _tap(controller, *MAP_CLOSE_X)
                time.sleep(1.2)
                break

            time.sleep(0.8)
            img = get_image(controller)
            still = _locate_signature(img, sig)
            if still is not None:
                _score2, _mx2, row_top2 = still
                rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                if _timer_green(rgb, row_top2 + STAR_OFFSET_Y) < 0.01:
                    logger.warning(
                        "logistics_auto_dispatch: order state did not change after dispatch"
                    )
                    break

            successful += 1
            PrintT(context, "logistics.dispatch_done")

        PrintT(context, "logistics.dispatch_finished", successful)
        return CustomAction.RunResult(success=True)
