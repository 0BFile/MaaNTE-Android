import time

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context

from utils.logger import logger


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
        controller = context.tasker.controller

        for attempt in range(3):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)

            withdraw = context.run_recognition(
                "WithdrawMoneyWithdraw", _screencap(controller)
            )
            if not (withdraw and withdraw.hit and withdraw.box):
                logger.warning("withdraw_money_claim: 提取收益 not found, skip")
                break

            _click_box(controller, withdraw.box)
            time.sleep(1.0)

            confirm = context.run_recognition(
                "确认收益", _screencap(controller)
            )
            if confirm and confirm.hit and confirm.box:
                _click_box(controller, confirm.box)
                time.sleep(1.0)
                # 奖励弹窗：点空白处关闭，再停 1 秒
                _tap(controller, 300, 360)
                time.sleep(1.0)
                return CustomAction.RunResult(success=True)

            logger.warning(
                "withdraw_money_claim: 确定 not found, retry %d", attempt + 1
            )
            time.sleep(1.0)

        # 没有「确定」或没有收益：点空白收起界面，交给下一个任务。
        _tap(controller, 300, 360)
        time.sleep(1.0)
        return CustomAction.RunResult(success=True)