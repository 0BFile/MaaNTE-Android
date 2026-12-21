"""从大世界进入钓鱼准备界面。
通过 OCR 识别"钓鱼"选项的坐标，
按下 Alt → 光标移到选项 → 松 Alt → 按 F 进入钓鱼准备界面。
这是可以在后台使用的，在大世界钓鱼旁边选择钓鱼选项进入的操作。
"""

import sys
import time

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context
from maa.pipeline import JOCR, JRecognitionType

from utils.logger import logger
from utils.maafocus import PrintT
from ..Common.utils import get_image, look_relative

# 钓鱼选项 OCR 搜索区域
OPTION_ROI = [726, 326, 182, 127]
# 多语言匹配
OPTION_TEXTS = ["钓鱼", "釣魚", "Fishing", "釣り"]

# 路线终点在交互范围边缘时，向前小步补进并检查「钓鱼」提示
APPROACH_WAIT_CHECKS = 3
APPROACH_WAIT_INTERVAL = 0.35
APPROACH_NUDGE_STEPS = 4
APPROACH_NUDGE_HOLD = 0.16
APPROACH_SCAN_STEPS = 12
APPROACH_SCAN_DRAG_PX = 120


def _fresh_controller(context: Context):
    return context.tasker.controller


def _fresh_image(context: Context):
    return get_image(_fresh_controller(context))


def _fish_prompt_visible(context: Context, image=None) -> bool:
    if image is None:
        image = _fresh_image(context)
    if image is None or getattr(image, "size", 0) == 0:
        return False
    try:
        ocr = context.run_recognition_direct(
            JRecognitionType.OCR,
            JOCR(roi=OPTION_ROI, expected=OPTION_TEXTS),
            image,
        )
    except Exception as exc:
        logger.debug("fish_approach_spot: OCR failed: %s", exc)
        return False
    return bool(ocr and ocr.hit and ocr.box)


def _nudge_forward(context: Context, hold: float = APPROACH_NUDGE_HOLD) -> None:
    """按住 W 触摸摇杆向前迈一小步。"""
    controller = _fresh_controller(context)
    controller.post_key_down(87).wait()
    try:
        time.sleep(hold)
    finally:
        controller.post_key_up(87).wait()


@AgentServer.custom_action("fish_approach_spot")
class FishApproachSpot(CustomAction):
    """到路线终点后若看不到「钓鱼」提示，向前小步补进/转动视角直到提示出现。"""

    def run(
        self, context: Context, argv: CustomAction.RunArg
    ) -> CustomAction.RunResult:
        if context.tasker.stopping:
            return CustomAction.RunResult(success=False)
        if _fish_prompt_visible(context):
            return CustomAction.RunResult(success=True)

        # 停下后交互提示可能稍晚出现，先短暂等待再补进
        for _ in range(APPROACH_WAIT_CHECKS):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)
            time.sleep(APPROACH_WAIT_INTERVAL)
            if _fish_prompt_visible(context):
                return CustomAction.RunResult(success=True)

        for step in range(1, APPROACH_NUDGE_STEPS + 1):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)
            PrintT(context, "autofish.approach_nudge", step)
            _nudge_forward(context)
            time.sleep(0.35)
            if _fish_prompt_visible(context):
                PrintT(context, "autofish.approach_found")
                return CustomAction.RunResult(success=True)

        PrintT(context, "autofish.approach_scan")
        for _ in range(APPROACH_SCAN_STEPS):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)
            look_relative(
                _fresh_controller(context),
                APPROACH_SCAN_DRAG_PX,
                0,
                steps=10,
                duration=0.22,
                contact=7,
            )
            time.sleep(0.45)
            if _fish_prompt_visible(context):
                PrintT(context, "autofish.approach_found")
                return CustomAction.RunResult(success=True)

        PrintT(context, "autofish.approach_failed")
        return CustomAction.RunResult(success=False)


@AgentServer.custom_action("enter_fishprepare")
class EnterFishPrepare(CustomAction):
    def run(
        self, context: Context, argv: CustomAction.RunArg
    ) -> CustomAction.RunResult:
        controller = context.tasker.controller

        # ① 截图
        image = controller.post_screencap().wait().get()

        # ② OCR 识别"钓鱼"选项位置
        ocr = context.run_recognition_direct(
            JRecognitionType.OCR,
            JOCR(roi=OPTION_ROI, expected=OPTION_TEXTS),
            image,
        )
        if not ocr or not ocr.hit or not ocr.box:
            logger.debug("enter_fishprepare: 未识别到钓鱼选项")
            return CustomAction.RunResult(success=False)

        x, y, w, h = ocr.box
        logger.debug("enter_fishprepare: 钓鱼选项位置 (%d, %d, %d, %d)", x, y, w, h)

        # ③ 按下 Alt
        context.run_action("__AltClickAltKeyDownAction")
        time.sleep(0.05)

        # ④ Pipeline TouchMove 挪光标（不点击）
        context.run_action(
            "_enter_fishprepare_move",
            pipeline_override={
                "_enter_fishprepare_move": {
                    "action": {"type": "TouchMove", "param": {"target": [x, y, w, h]}},
                },
            },
        )
        time.sleep(0.2)
        logger.debug("enter_fishprepare: 光标移到 (%d, %d, %d, %d)", x, y, w, h)

        # ⑤ 松开 Alt
        context.run_action("__AltClickAltKeyUpAction")
        time.sleep(0.05)

        # ⑥ 按 F 进入
        controller.post_key_down(0x46).wait()
        time.sleep(0.03)
        controller.post_key_up(0x46).wait()

        if sys.platform == "android":
            # 切到钓鱼模式：F/E/R 映射到钓鱼界面右下角按钮（抛竿/鱼饵/商店）
            controller.post_key_down(252).wait()
            controller.post_key_up(252).wait()
        logger.debug("enter_fishprepare: 完成")
        return CustomAction.RunResult(success=True)
