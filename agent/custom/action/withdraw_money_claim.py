import time

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context
from maa.pipeline import JOCR, JRecognitionType

from utils.logger import logger
from utils.maafocus import PrintT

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


def _box_center(box) -> tuple[int, int]:
    if isinstance(box, (list, tuple)):
        return box[0] + box[2] // 2, box[1] + box[3] // 2
    return box.x + box.w // 2, box.y + box.h // 2


def _click_box(controller, box):
    x, y = _box_center(box)
    controller.post_touch_move(x, y).wait()
    controller.post_touch_down(x, y).wait()
    time.sleep(0.05)
    controller.post_touch_up().wait()
    time.sleep(0.05)


def _tap(controller, x, y):
    controller.post_touch_move(x, y).wait()
    controller.post_touch_down(x, y).wait()
    time.sleep(0.05)
    controller.post_touch_up().wait()
    time.sleep(0.05)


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
                        # 奖励弹窗：点空白处关闭，再停 1 秒
                        _tap(context.tasker.controller, 300, 360)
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

        # 没有「确认收益」或没有收益：点空白收起界面，交给下一个任务，
        # 但必须返回失败让 App 上报任务错误，不能静默成功。
        try:
            _tap(context.tasker.controller, 300, 360)
        except Exception as exc:
            logger.warning("withdraw_money_claim: tap blank failed: %s", exc)
        time.sleep(1.0)
        if withdraw_seen:
            logger.error("withdraw_money_claim: 确认收益 not found after retries")
            PrintT(context, "withdraw.confirm_missing")
        else:
            logger.error("withdraw_money_claim: 提取收益 button never found")
            PrintT(context, "withdraw.withdraw_not_found")
        return CustomAction.RunResult(success=False)
