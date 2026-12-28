import sys
import time

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context

from utils.logger import logger
from utils.maafocus import PrintT

from ..Common.utils import wait_tap_interval


def _screencap(controller):
    controller.post_screencap().wait()
    return controller.cached_image


def _click_box(controller, box):
    x = box.x + box.w // 2
    y = box.y + box.h // 2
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


@AgentServer.custom_action("bidking_collect_income")
class BidKingCollectIncome(CustomAction):
    """领取即刻落槌大厅的展览柜收益。

    只在 Android 执行；Windows 直接返回成功，保持原任务行为。
    """

    def run(self, context: Context, _argv) -> CustomAction.RunResult:
        if sys.platform != "android":
            return CustomAction.RunResult(success=True)

        controller = context.tasker.controller
        PrintT(context, "bidking.income_check")

        button = context.run_recognition(
            "BidKingIncomeButton", _screencap(controller)
        )
        if not (button and button.hit and button.box):
            logger.debug("bidking_collect_income: 当前没有可领取收益，跳过")
            PrintT(context, "bidking.income_none")
            return CustomAction.RunResult(success=True)

        PrintT(context, "bidking.income_open")
        _click_box(controller, button.box)
        time.sleep(1.0)

        claim = context.run_recognition(
            "BidKingIncomeClaimButton", _screencap(controller)
        )
        if claim and claim.hit and claim.box:
            PrintT(context, "bidking.income_claim")
            _click_box(controller, claim.box)
            time.sleep(1.0)

        popup = context.run_recognition(
            "BidKingIncomePopup", _screencap(controller)
        )
        if popup and popup.hit:
            PrintT(context, "bidking.income_popup")
            _tap(controller, 300, 360)
            time.sleep(1.0)

        PrintT(context, "bidking.income_done")
        return CustomAction.RunResult(success=True)