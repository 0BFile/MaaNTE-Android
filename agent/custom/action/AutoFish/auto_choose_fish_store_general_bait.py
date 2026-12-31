from __future__ import annotations

import re
import time

from maa.agent.agent_server import AgentServer
from maa.context import Context
from maa.custom_action import CustomAction
from maa.pipeline import JOCR, JRecognitionType, JTemplateMatch

from utils.logger import logger

from ..Common.utils import click_rect_random, get_image
from .fish_params import load_custom_action_params

STORE_ROI = (26, 81, 440, 585)
# 兜底模板：安卓商店第一行第三个「万能鱼饵」用贝壳（鱼鳞币）结算，价格 5；
# 模板裁剪自该卡片下方「万能鱼饵 + 贝壳 5」，与第一行第二个 100 金币券版本区分。
BAIT_TEMPLATE = ["Fish/FishStoreGeneralBait.png"]
BAIT_DETAIL_ROI = (1005, 110, 210, 60)
SHELL_COST_TEMPLATE = ["Fish/FishStoreShellCost.png"]
SHELL_COST_ROI = (1040, 555, 200, 70)
BAIT_NAMES = [
    "万能鱼饵",
    "萬能魚餌",
    r"(?i)Universal\s*Bait",
    "万能釣り餌",
    "만능 미끼",
]
TARGET_PRICE = "5"


def _box_to_rect(box) -> list[int] | None:
    if box is None:
        return None
    if isinstance(box, (list, tuple)) and len(box) >= 4:
        return [int(box[0]), int(box[1]), int(box[2]), int(box[3])]
    if all(hasattr(box, attr) for attr in ("x", "y", "w", "h")):
        return [int(box.x), int(box.y), int(box.w), int(box.h)]
    return None


def _rect_close(a: list[int], b: list[int], distance: float = 24.0) -> bool:
    ax, ay = a[0] + a[2] / 2, a[1] + a[3] / 2
    bx, by = b[0] + b[2] / 2, b[1] + b[3] / 2
    return ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5 < distance


def _is_bait_name(text: str) -> bool:
    value = (text or "").strip()
    if not value:
        return False
    for name in BAIT_NAMES:
        if name.startswith("(?i)"):
            if re.search(name[4:], value, re.I):
                return True
        elif name in value:
            return True
    return ("万能" in value or "萬能" in value) and (
        "鱼饵" in value or "魚餌" in value
    )


def _ocr_name_boxes(context: Context, image) -> list[list[int]]:
    """OCR 商店列表，返回所有「万能鱼饵」名称框 [x, y, w, h]."""
    result = context.run_recognition_direct(
        JRecognitionType.OCR,
        JOCR(roi=STORE_ROI, expected=BAIT_NAMES, threshold=0.3),
        image,
    )
    if result is None or not getattr(result, "hit", False):
        return []
    boxes: list[list[int]] = []
    for attr in ("filtered_results", "all_results"):
        for item in getattr(result, attr, None) or []:
            text = getattr(item, "text", "") or ""
            rect = _box_to_rect(getattr(item, "box", None))
            if rect is None or not _is_bait_name(text):
                continue
            if any(_rect_close(rect, old) for old in boxes):
                continue
            boxes.append(rect)
    return boxes


def _ocr_price_is_target(context: Context, image, name_rect: list[int], price: str) -> bool:
    """读取名称框正下方价格行，判断是否为目标价格（5 贝壳）。"""
    x, y, w, h = name_rect
    cx = x + w // 2
    roi_x = max(STORE_ROI[0], cx - 58)
    roi_w = min(116, STORE_ROI[0] + STORE_ROI[2] - roi_x)
    roi_y = min(STORE_ROI[1] + STORE_ROI[3] - 28, y + h)
    roi = (roi_x, roi_y, roi_w, 28)
    result = context.run_recognition_direct(
        JRecognitionType.OCR,
        JOCR(roi=roi, expected=[price], threshold=0.3),
        image,
    )
    if result is None or not getattr(result, "hit", False):
        return False
    texts: list[str] = []
    for attr in ("filtered_results", "all_results"):
        for item in getattr(result, attr, None) or []:
            texts.append((getattr(item, "text", "") or "").strip())
    if not texts:
        best = getattr(result, "best_result", None)
        if best is not None:
            texts.append((getattr(best, "text", "") or "").strip())
    return any(re.fullmatch(re.escape(price), value) for value in texts)


def _ocr_card_click_rect(name_rect: list[int]) -> list[int]:
    """名称框上方是鱼饵图标，点击图标中心区域选中该卡片。"""
    x, y, w, h = name_rect
    cx = x + w // 2
    click_y = max(0, y - 52)
    return [max(0, cx - 28), click_y, 56, 40]


def _candidate_box(context: Context, image, index: int, threshold: float):
    result = context.run_recognition_direct(
        JRecognitionType.TemplateMatch,
        JTemplateMatch(
            template=BAIT_TEMPLATE,
            roi=STORE_ROI,
            threshold=[threshold],
            order_by="Score",
            index=index,
            green_mask=True,
        ),
        image,
    )
    if result is None or not result.hit or result.best_result is None:
        return None
    box = getattr(result.best_result, "box", None)
    if not box or len(box) != 4:
        return None
    return tuple(int(value) for value in box)


def _collect_candidates(
    context: Context, image, threshold: float, max_candidates: int
) -> list[tuple[int, int, int, int]]:
    candidates = []
    for index in range(max_candidates):
        box = _candidate_box(context, image, index, threshold)
        if box is None:
            break
        x, y, w, h = box
        center = (x + w / 2, y + h / 2)
        if any(
            ((center[0] - old_x - old_w / 2) ** 2 + (center[1] - old_y - old_h / 2) ** 2) ** 0.5
            < 24
            for old_x, old_y, old_w, old_h in candidates
        ):
            continue
        candidates.append(box)
    return candidates


def _is_general_bait(context: Context, image) -> bool:
    result = context.run_recognition_direct(
        JRecognitionType.OCR,
        JOCR(roi=BAIT_DETAIL_ROI, expected=BAIT_NAMES, threshold=0.3),
        image,
    )
    if not (result and result.hit):
        return False
    cost = context.run_recognition_direct(
        JRecognitionType.TemplateMatch,
        JTemplateMatch(
            template=SHELL_COST_TEMPLATE,
            roi=SHELL_COST_ROI,
            threshold=[0.7],
            order_by="Score",
            index=0,
        ),
        image,
    )
    return bool(cost and cost.hit)


def _candidate_click_rect(box: tuple[int, int, int, int]) -> list[int]:
    """模板只覆盖卡片下半部（名称+价格），点击其上方图标中心区域。"""
    x, y, w, h = box
    return [x + w // 4, max(0, y - h), max(1, w // 2), max(1, h)]


def _collect_click_rects(
    context: Context, image, threshold: float, max_candidates: int
) -> tuple[list[list[int]], str]:
    """优先 OCR 识别「万能鱼饵 + 价格 5」，失败再退回模板候选。"""
    click_rects: list[list[int]] = []
    for name_rect in _ocr_name_boxes(context, image):
        if _ocr_price_is_target(context, image, name_rect, TARGET_PRICE):
            click_rects.append(_ocr_card_click_rect(name_rect))
    if click_rects:
        return click_rects, "ocr"

    candidates = _collect_candidates(context, image, threshold, max_candidates)
    return [_candidate_click_rect(box) for box in candidates], "template"


@AgentServer.custom_action("auto_choose_fish_store_general_bait")
class AutoChooseFishStoreGeneralBait(CustomAction):
    def run(
        self, context: Context, argv: CustomAction.RunArg
    ) -> CustomAction.RunResult:
        params = load_custom_action_params(argv.custom_action_param)
        threshold = float(params.get("candidate_threshold", 0.6))
        max_candidates = max(1, int(params.get("max_candidates", 8)))
        detail_timeout_ms = max(200, int(params.get("detail_timeout_ms", 1200)))

        controller = context.tasker.controller
        image = get_image(controller)
        click_rects, source = _collect_click_rects(
            context, image, threshold, max_candidates
        )
        if not click_rects:
            logger.warning("商店中未找到万能鱼饵候选")
            return CustomAction.RunResult(success=False)

        logger.debug(
            "商店找到 %d 个万能鱼饵候选（来源=%s，目标价格=%s）",
            len(click_rects),
            source,
            TARGET_PRICE,
        )
        for index, click_rect in enumerate(click_rects, start=1):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)
            click_rect_random(controller, click_rect, scale=0.5)
            deadline = time.monotonic() + detail_timeout_ms / 1000.0
            while time.monotonic() < deadline:
                if context.tasker.stopping:
                    return CustomAction.RunResult(success=False)
                image = get_image(controller)
                if _is_general_bait(context, image):
                    logger.debug(
                        "第 %d 个候选通过万能鱼饵名称与贝壳消耗确认（来源=%s）",
                        index,
                        source,
                    )
                    return CustomAction.RunResult(success=True)
                time.sleep(0.05)
            logger.debug("第 %d 个候选未通过确认，尝试下一个", index)

        logger.warning("所有鱼饵候选均未通过万能鱼饵确认")
        return CustomAction.RunResult(success=False)
