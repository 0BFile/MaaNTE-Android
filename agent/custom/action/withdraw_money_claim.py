import time

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context
from maa.pipeline import JOCR, JRecognitionType

from utils.logger import logger
from utils.maafocus import PrintT

TOAST_ROI = [200, 320, 880, 80]
NO_INCOME_TEXTS = ["没有收益可以领取", "沒有收益可以領取", "没有收益可以領取"]
SETTLING_TEXTS = ["收益结算中", "收益結算中", "请稍后再试", "請稍後再試"]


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


def _click_box(controller, box):
    x = box.x + box.w // 2
    y = box.y + box.h // 2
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

    如果点完「提取收益」后没有出现「确定」，重新识别并点击「提取收益」，
    最多重试 3 次。每一步之间停 1 秒，给手机端动画留时间。
    """

    def run(self, context: Context, _argv) -> CustomAction.RunResult:
        for attempt in range(3):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)

            controller = context.tasker.controller
            withdraw = context.run_recognition(
                "WithdrawMoneyWithdraw", _screencap(controller)
            )
            if not (withdraw and withdraw.hit and withdraw.box):
                logger.warning("withdraw_money_claim: 提取收益 not found, skip")
                break

            _click_box(controller, withdraw.box)
            time.sleep(1.0)

            controller = context.tasker.controller
            image = _screencap(controller)
            if _has_toast(context, image, NO_INCOME_TEXTS):
                PrintT(context, "withdraw.no_income")
                return CustomAction.RunResult(success=False)
            if _has_toast(context, image, SETTLING_TEXTS):
                PrintT(context, "withdraw.settling")
                return CustomAction.RunResult(success=False)

            confirm = context.run_recognition("确认收益", image)
            if confirm and confirm.hit and confirm.box:
                _click_box(controller, confirm.box)
                time.sleep(1.0)
                # 奖励弹窗：点空白处关闭，再停 1 秒
                _tap(context.tasker.controller, 300, 360)
                time.sleep(1.0)
                return CustomAction.RunResult(success=True)

            logger.warning(
                "withdraw_money_claim: 确定 not found, retry %d", attempt + 1
            )
            time.sleep(1.0)

        # 没有「确定」或没有收益：点空白收起界面，交给下一个任务。
        _tap(context.tasker.controller, 300, 360)
        time.sleep(1.0)
        return CustomAction.RunResult(success=True)