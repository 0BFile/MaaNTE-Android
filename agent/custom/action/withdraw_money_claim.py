import time

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context
from maa.pipeline import JOCR, JRecognitionType

from utils.logger import logger
from utils.maafocus import PrintT

from .Common.utils import click_rect_random, wait_tap_interval

TOAST_ROI = [200, 320, 880, 80]
# 匹配完整提示句（覆盖简繁及常见逗号/空格差异），避免宽 ROI 下半句误匹配其它提示。
NO_INCOME_TEXTS = [
    "没有收益可以领取",
    "沒有收益可以領取",
    "没有收益可以領取",
    "沒有收益可以领取",
]
SETTLING_TEXTS = [
    "收益结算中，请稍后再试",
    "收益结算中,请稍后再试",
    "收益结算中, 请稍后再试",
    "收益结算中 请稍后再试",
    "收益结算中请稍后再试",
    "收益結算中，請稍後再試",
    "收益結算中,請稍後再試",
    "收益結算中, 請稍後再試",
    "收益結算中 請稍後再試",
    "收益結算中請稍後再試",
]
MAX_ATTEMPTS = 3
# 点击「提取收益」后轮询确认弹窗/toast 的窗口，避免低帧率或动画慢时单帧漏检。
POLL_INTERVAL_SEC = 0.5
POLL_TIMEOUT_SEC = 8.0
# 重试前如果「提取收益」按钮已被延迟弹出的确认弹窗遮住，再短轮询一次确认结果。
DELAYED_CONFIRM_TIMEOUT_SEC = 3.0
# 奖励/营收报告弹窗底部中央提示「点击空白区域关闭」，优先 OCR 定位后点击
BLANK_CLOSE_ROI = [180, 440, 920, 260]
BLANK_CLOSE_TEXTS = [
    "点击空白区域关闭",
    "點擊空白區域關閉",
    "(?i)Press\\s*empty\\s*area\\s*to\\s*close",
    "空白を押して閉じる",
    "빈 곳을 터치해 닫기",
]


def _has_toast(context: Context, image, expected: list[str]) -> bool:
    if image is None or getattr(image, "size", 0) == 0:
        return False
    try:
        detail = context.run_recognition_direct(
            JRecognitionType.OCR,
            JOCR(roi=TOAST_ROI, expected=expected, threshold=0.5),
            image,
        )
    except Exception as exc:
        logger.debug("withdraw_money_claim: toast OCR failed: %s", exc)
        return False
    return bool(detail and detail.hit)


def _screencap(controller):
    controller.post_screencap().wait()
    return controller.cached_image


def _safe_screencap(context: Context):
    try:
        return _screencap(context.tasker.controller)
    except Exception as exc:
        logger.warning("withdraw_money_claim: screencap failed: %s", exc)
        return None


def _recognize(context: Context, name: str, image):
    if image is None:
        return None
    try:
        return context.run_recognition(name, image)
    except Exception as exc:
        logger.warning(
            "withdraw_money_claim: recognition %s failed: %s", name, exc
        )
        return None


def _box_rect(box):
    """兼容 list/Rect 两种识别框，返回 [x, y, w, h]。"""
    if isinstance(box, (list, tuple)) and len(box) >= 4:
        return [int(box[0]), int(box[1]), int(box[2]), int(box[3])]
    if all(hasattr(box, key) for key in ("x", "y", "w", "h")):
        return [int(box.x), int(box.y), int(box.w), int(box.h)]
    return None


def _box_center(box) -> tuple[int, int]:
    if isinstance(box, (list, tuple)):
        return box[0] + box[2] // 2, box[1] + box[3] // 2
    return box.x + box.w // 2, box.y + box.h // 2


def _click_box(controller, box):
    x, y = _box_center(box)
    wait_tap_interval(x, y)
    controller.post_touch_move(x, y).wait()
    controller.post_touch_down(x, y).wait()
    time.sleep(0.05)
    controller.post_touch_up().wait()
    time.sleep(0.05)


def _tap(controller, x, y):
    wait_tap_interval(x, y)
    controller.post_touch_move(x, y).wait()
    controller.post_touch_down(x, y).wait()
    time.sleep(0.05)
    controller.post_touch_up().wait()
    time.sleep(0.05)


def _close_top_right_x(
    context: Context, fallback_x: int, fallback_y: int, wait: float = 1.2
) -> bool:
    """点击右上角关闭 X：优先 CloseButton 模板，失败用不随机固定点兜底。"""
    image = _safe_screencap(context)
    if image is not None:
        try:
            detail = context.run_recognition("CloseButton", image)
        except Exception as exc:
            logger.debug("withdraw_money_claim: CloseButton template failed: %s", exc)
            detail = None
        if detail and detail.hit and detail.box is not None:
            _click_box(context.tasker.controller, detail.box)
            time.sleep(wait)
            return True
    _tap(context.tasker.controller, fallback_x, fallback_y)
    time.sleep(wait)
    return False


def _dismiss_blank_popup(context: Context, timeout: float = 2.0) -> bool:
    """关闭「点击空白区域关闭」弹窗：OCR 定位提示文字后在其框内随机点击，失败才固定点兜底。"""
    deadline = time.monotonic() + timeout
    while True:
        image = _safe_screencap(context)
        if image is not None:
            try:
                detail = context.run_recognition_direct(
                    JRecognitionType.OCR,
                    JOCR(
                        roi=BLANK_CLOSE_ROI,
                        expected=BLANK_CLOSE_TEXTS,
                        threshold=0.45,
                    ),
                    image,
                )
            except Exception as exc:
                logger.debug("withdraw_money_claim: blank close OCR failed: %s", exc)
                detail = None
            if detail and detail.hit and detail.best_result is not None:
                box = getattr(detail.best_result, "box", None)
                rect = _box_rect(box)
                if rect is not None:
                    # 在 OCR 命中的「点击空白区域关闭」目标框中心安全区内随机点击
                    click_rect_random(context.tasker.controller, rect, scale=0.5)
                    time.sleep(1.0)
                    return True
        if time.monotonic() >= deadline:
            break
        time.sleep(0.4)
    # 兜底：不随机固定空白点（OCR 未命中时仍尝试关闭弹窗）
    _tap(context.tasker.controller, 300, 360)
    time.sleep(1.0)
    return False


@AgentServer.custom_action("withdraw_money_claim")
class WithdrawMoneyClaim(CustomAction):
    """一咖舍：OCR 提取收益 → OCR 确定 → 点空白退出。

    点击「提取收益」后在短时间窗口内轮询 toast 与「确认收益」：
    - 命中「没有收益」/「收益结算中」提示：立即打印对应错误并返回失败；
    - 出现「确认收益」：点击、关闭奖励弹窗后返回成功；
    - 窗口内无结果：重新识别并点击「提取收益」，最多重试 3 次；
    - 最终仍未确认（包括找不到「提取收益」按钮）：点空白收起界面并返回失败。
    """

    def _wait_for_result(self, context: Context, timeout: float = POLL_TIMEOUT_SEC):
        deadline = time.monotonic() + timeout
        while True:
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)

            time.sleep(POLL_INTERVAL_SEC)
            image = _safe_screencap(context)
            if image is not None:
                if _has_toast(context, image, NO_INCOME_TEXTS):
                    PrintT(context, "withdraw.no_income")
                    return CustomAction.RunResult(success=False)
                if _has_toast(context, image, SETTLING_TEXTS):
                    PrintT(context, "withdraw.settling")
                    return CustomAction.RunResult(success=False)

                confirm = _recognize(context, "确认收益", image)
                if confirm and confirm.hit and confirm.box is not None:
                    try:
                        _click_box(context.tasker.controller, confirm.box)
                        time.sleep(1.0)
                        # 奖励弹窗：OCR 识别「点击空白区域关闭」后点击关闭
                        _dismiss_blank_popup(context, timeout=2.0)
                        time.sleep(0.4)
                        # 一咖舍商铺管理 X -> 返回都市大亨 -> 都市大亨 X -> 返回大世界
                        _close_top_right_x(context, 1217, 38, wait=1.2)
                        _close_top_right_x(context, 1212, 47, wait=1.2)
                    except Exception as exc:
                        logger.warning(
                            "withdraw_money_claim: confirm flow failed: %s", exc
                        )
                        return CustomAction.RunResult(success=False)
                    time.sleep(1.0)
                    return CustomAction.RunResult(success=True)

            if time.monotonic() >= deadline:
                return None

    def run(self, context: Context, _argv) -> CustomAction.RunResult:
        withdraw_seen = False
        for attempt in range(MAX_ATTEMPTS):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)

            image = _safe_screencap(context)
            withdraw = _recognize(context, "WithdrawMoneyWithdraw", image)
            if not (withdraw and withdraw.hit and withdraw.box is not None):
                if attempt > 0:
                    # 低性能下「营收报告」弹窗可能在上一轮超时后才出现，
                    # 此时按钮已被弹窗遮住；补查一次确认弹窗/toast。
                    result = self._wait_for_result(
                        context, timeout=DELAYED_CONFIRM_TIMEOUT_SEC
                    )
                    if result is not None:
                        return result
                logger.warning(
                    "withdraw_money_claim: 提取收益 not found (attempt %d)",
                    attempt + 1,
                )
                break

            withdraw_seen = True
            try:
                _click_box(context.tasker.controller, withdraw.box)
            except Exception as exc:
                logger.warning(
                    "withdraw_money_claim: click 提取收益 failed: %s", exc
                )
                break

            result = self._wait_for_result(context)
            if result is not None:
                return result

            logger.warning(
                "withdraw_money_claim: 确认收益 not found within %.1fs (attempt %d/%d)",
                POLL_TIMEOUT_SEC,
                attempt + 1,
                MAX_ATTEMPTS,
            )
            if attempt < MAX_ATTEMPTS - 1:
                time.sleep(1.0)

        if context.tasker.stopping:
            return CustomAction.RunResult(success=False)

        # 没有「确认收益」或没有收益：用 OCR 提示/空白点收起界面，交给下一个任务，
        # 但必须返回失败让 App 上报任务错误，不能静默成功。
        try:
            _dismiss_blank_popup(context, timeout=1.2)
        except Exception as exc:
            logger.warning("withdraw_money_claim: dismiss popup failed: %s", exc)
        time.sleep(1.0)
        if withdraw_seen:
            logger.error("withdraw_money_claim: 确认收益 not found after retries")
            PrintT(context, "withdraw.confirm_missing")
        else:
            logger.error("withdraw_money_claim: 提取收益 button never found")
            PrintT(context, "withdraw.withdraw_not_found")
        return CustomAction.RunResult(success=False)
