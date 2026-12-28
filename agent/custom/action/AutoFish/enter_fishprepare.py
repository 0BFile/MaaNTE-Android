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

from utils.logger import logger
from utils.maafocus import PrintT
from ..Common.fish_prompt import detect_fish_prompt, find_fish_prompt
from ..Common.utils import click_rect, get_image, look_relative

# 路线终点在交互范围边缘时，附近小步搜索并检查「钓鱼」提示。
# 地图定位 1px≈0.6m，且低性能前台帧率下 0.16s 的短按可能整帧丢失；改用 0.34s 的
# 脉冲按镜头方向小步走（W/A/S/D 在 Android 映射为浮动摇杆），每一步后重新截图确认。
# 停下后 NPC 招呼对话（「哟，你也来钓鱼啊！」）会先占用提示区域，等 10 次约 3.5s
# 覆盖一段对话时长，避免把对话误判成提示或过早开始小步补进。
APPROACH_WAIT_CHECKS = 10
APPROACH_WAIT_INTERVAL = 0.35
APPROACH_STEP_HOLD = 0.34
# 松键后角色还有一小段滑行：等停稳再判定，避免滑过提示圈时瞬时命中，
# 后续节点用新截图重新识别时提示又消失了。
APPROACH_STEP_SETTLE = 0.45
# 键码：87=W 前进，83=S 后退，65=A 左移，68=D 右移
# 先向前覆盖「停在目标前 tolerance 内」的偏差，再沿左右两列折返扫过附近区域。
APPROACH_SEARCH_PATH: list[tuple[int, float]] = [
    (87, APPROACH_STEP_HOLD),
    (87, APPROACH_STEP_HOLD),
    (87, APPROACH_STEP_HOLD),
    (87, APPROACH_STEP_HOLD),
    (68, APPROACH_STEP_HOLD),
    (83, APPROACH_STEP_HOLD),
    (83, APPROACH_STEP_HOLD),
    (83, APPROACH_STEP_HOLD),
    (83, APPROACH_STEP_HOLD),
    (83, APPROACH_STEP_HOLD),
    (65, APPROACH_STEP_HOLD),
    (65, APPROACH_STEP_HOLD),
    (87, APPROACH_STEP_HOLD),
    (87, APPROACH_STEP_HOLD),
    (87, APPROACH_STEP_HOLD),
    (87, APPROACH_STEP_HOLD),
    (87, APPROACH_STEP_HOLD),
]
APPROACH_SCAN_STEPS = 12
APPROACH_SCAN_DRAG_PX = 120


def _fresh_controller(context: Context):
    return context.tasker.controller


def _fresh_image(context: Context):
    return get_image(_fresh_controller(context))


def _fish_prompt_state(context: Context, image=None) -> tuple[bool, bool]:
    """返回 (钓鱼提示可见, 看到含「钓鱼」的 NPC 对话)。"""
    if image is None:
        image = _fresh_image(context)
    if image is None or getattr(image, "size", 0) == 0:
        return False, False
    box, dialogue_seen = detect_fish_prompt(context, image)
    return box is not None, dialogue_seen


def _fish_prompt_visible(context: Context, image=None) -> bool:
    prompt_visible, _ = _fish_prompt_state(context, image)
    return prompt_visible


def _press_key(context: Context, key_code: int, hold: float) -> None:
    """按住方向键对应的触摸摇杆走一小步。"""
    controller = _fresh_controller(context)
    controller.post_key_down(key_code).wait()
    try:
        time.sleep(hold)
    finally:
        controller.post_key_up(key_code).wait()


@AgentServer.custom_action("fish_approach_spot")
class FishApproachSpot(CustomAction):
    """到路线终点后若看不到「钓鱼」提示，向前小步补进/转动视角直到提示出现。"""

    def run(
        self, context: Context, argv: CustomAction.RunArg
    ) -> CustomAction.RunResult:
        if context.tasker.stopping:
            return CustomAction.RunResult(success=False)
        prompt_visible, _ = _fish_prompt_state(context)
        if prompt_visible:
            return CustomAction.RunResult(success=True)

        # 停下后交互提示可能稍晚出现；NPC 招呼对话期间提示区域被对话占用，
        # 等待窗口覆盖对话时长，对话结束后再确认提示。
        for _ in range(APPROACH_WAIT_CHECKS):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)
            time.sleep(APPROACH_WAIT_INTERVAL)
            prompt_visible, _ = _fish_prompt_state(context)
            if prompt_visible:
                return CustomAction.RunResult(success=True)

        for step, (key_code, hold) in enumerate(APPROACH_SEARCH_PATH, start=1):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)
            PrintT(context, "autofish.approach_nudge", step)
            _press_key(context, key_code, hold)
            time.sleep(APPROACH_STEP_SETTLE)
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

        # ② OCR 识别"钓鱼"选项位置（整词匹配标签，避免命中包含「钓鱼」的 NPC 对话）
        box = find_fish_prompt(context, image)
        if box is None:
            logger.debug("enter_fishprepare: 未识别到钓鱼选项")
            return CustomAction.RunResult(success=False)

        x, y, w, h = box
        logger.debug("enter_fishprepare: 钓鱼选项位置 (%d, %d, %d, %d)", x, y, w, h)

        if sys.platform == "android":
            # Android 直接点击 OCR 识别框中心（替代桌面 Alt+移光标+按 F）
            click_rect(controller, [x, y, w, h], 0.05)
            time.sleep(0.3)
            controller.post_key_down(252).wait()
            controller.post_key_up(252).wait()
            logger.debug("enter_fishprepare: Android OCR 点击钓鱼提示并切换钓鱼模式")
            return CustomAction.RunResult(success=True)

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
