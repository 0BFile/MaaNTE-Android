import sys
import time
import json
import random

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context

from utils.maafocus import PrintT
from utils.logger import logger

from ..Common.utils import (
    click_rect,
    click_rect_multiple,
    click_rect_random,
    get_image,
    look_relative,
)
from .utils import wait_and_claim, press_key_f, make_croissant, make_cake, make_bread

# 营业界面左上角退出按钮：Android 1280x720 后台图标在 x43..68,y21..50，
# 桌面版 [11,12,38,37] 在 Android 上点不到图标。
EXIT_ROI = [41, 19, 30, 34] if sys.platform == "android" else [11, 12, 38, 37]
# Android 退出按钮模板识别节点（由 platform_overrides.json 的 make_coffee_lite profile 注入）
EXIT_BUTTON_NODE = "MakeCoffeeAndroidExitButton"
# 选关列表滚动：Android 上 context.run_action("MakeCoffeeScrollToTop") 会因节点
# 没有识别结果（reco_id=0）被 AgentServer 回调直接判失败且不执行，改为直接滑动。
# 标定区域：X 40..240、Y 280..675；每次随机起落点并保证向下拖拽 ΔY >= 100（回顶方向）。
ANDROID_SCROLL_X_RANGE = (40, 240)
ANDROID_SCROLL_Y_RANGE = (280, 675)
ANDROID_SCROLL_MIN_DY = 100
ANDROID_SCROLL_DURATION_MS = 300


def _android_scroll_stage_list(controller):
    """在标定区域内随机起落点向下拖动选关列表，保证 ΔY >= 100。"""
    x1 = random.uniform(*ANDROID_SCROLL_X_RANGE)
    x2 = random.uniform(*ANDROID_SCROLL_X_RANGE)
    y_low, y_high = ANDROID_SCROLL_Y_RANGE
    y1 = random.randint(y_low, y_high - ANDROID_SCROLL_MIN_DY)
    y2 = random.randint(y1 + ANDROID_SCROLL_MIN_DY, y_high)
    x1 = int(round(x1))
    x2 = int(round(x2))
    controller.post_swipe(
        x1,
        y1,
        x2,
        y2,
        ANDROID_SCROLL_DURATION_MS,
    ).wait()
    logger.debug(
        "AutoCoffeeLite android stage scroll: (%d,%d)->(%d,%d)",
        x1,
        y1,
        x2,
        y2,
    )


def click_exit_button(context, controller, img, exit_roi):
    """Android 优先模板识别退出按钮并点击识别框安全区随机；识别失败回退固定中心（不随机）。"""
    if sys.platform != "android":
        click_rect_multiple(controller, exit_roi)
        return
    try:
        result = context.run_recognition(EXIT_BUTTON_NODE, img)
    except Exception as exc:  # noqa: BLE001 - 识别节点缺失/异常时回退固定兜底
        logger.warning("AutoCoffeeLite exit button recognition failed: %s", exc)
        result = None
    if result and result.hit and result.box is not None:
        box = [result.box.x, result.box.y, result.box.w, result.box.h]
        logger.debug("AutoCoffeeLite exit button matched box=%s", box)
        for _ in range(3):
            click_rect_random(controller, box, delay=0.05, scale=0.5)
        return
    logger.warning(
        "AutoCoffeeLite exit button not recognized, fallback fixed center roi=%s",
        exit_roi,
    )
    # 退出类按钮兜底必须固定中心、不随机
    click_rect(controller, exit_roi)


@AgentServer.custom_action("coffee_fail_android")
class AutoMakeCoffeeLiteFail(CustomAction):
    """平民版失败收尾：保持 success=False，让 MaaFramework 将任务标为 Failed。"""

    def run(
        self, context: Context, argv: CustomAction.RunArg
    ) -> CustomAction.RunResult:
        return CustomAction.RunResult(success=False)


@AgentServer.custom_action("coffee_vault_counter_android")
class AutoMakeCoffeeLiteVaultCounter(CustomAction):
    """到达一咖舍店内后，走到柜台前直到看到「店长特供」提示。

    之前只按固定朝向往前跳：CoffeeNavigation 的终点和镜头朝向随寻路略有偏差，
    经常没对准柜台而是撞向座椅/墙，5 次跳完仍看不到提示（时好时坏）。现在改为
    小步前进 + 45° 转镜头做环形搜索，并在每次移动后 OCR 检查店长特供提示；
    提示在柜台顾客侧就能出现，不再依赖跳上柜台。
    """

    PROMPT_NODE = "MakeCoffeeAndroidEnterShop"
    MAX_ATTEMPTS = 16
    WALK_PULSE_SECONDS = 0.55
    # 120px ≈ 31.6°；170px ≈ 45°，8 个方向一圈
    TURN_DRAG_PX = 170
    TURN_STEPS = 8
    TURN_DURATION_SECONDS = 0.2

    def run(
        self, context: Context, argv: CustomAction.RunArg
    ) -> CustomAction.RunResult:
        if sys.platform != "android":
            return CustomAction.RunResult(success=True)
        controller = context.tasker.controller

        def prompt_visible() -> bool:
            img = get_image(controller)
            if img is None or getattr(img, "size", 0) == 0:
                return False
            try:
                result = context.run_recognition(self.PROMPT_NODE, img)
            except Exception:
                return False
            return bool(result and result.hit)

        def walk_forward(seconds: float) -> None:
            controller.post_key_down(87).wait()  # W：前进（浮动摇杆）
            try:
                time.sleep(seconds)
            finally:
                try:
                    controller.post_key_up(87).wait()
                except Exception:
                    pass

        for attempt in range(self.MAX_ATTEMPTS):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)
            if prompt_visible():
                return CustomAction.RunResult(success=True)
            walk_forward(self.WALK_PULSE_SECONDS)
            time.sleep(0.15)
            if prompt_visible():
                return CustomAction.RunResult(success=True)
            look_relative(
                controller,
                self.TURN_DRAG_PX,
                0,
                steps=self.TURN_STEPS,
                duration=self.TURN_DURATION_SECONDS,
                contact=7,
            )
            time.sleep(0.25)
        return CustomAction.RunResult(success=bool(prompt_visible()))


@AgentServer.custom_action("auto_make_coffee_lite")
class AutoMakeCoffeeLite(CustomAction):

    def run(
        self, context: Context, argv: CustomAction.RunArg
    ) -> CustomAction.RunResult:
        PrintT(context, "coffee.started")
        controller = context.tasker.controller
        make_count = 10
        check_freq = 0.5
        timeout = 5
        if argv.custom_action_param:
            try:
                params = json.loads(argv.custom_action_param)
                make_count = params.get("count", 10)
                check_freq = params.get("freq", 0.5)
                timeout = params.get("timeout", 5)
            except json.JSONDecodeError as e:  
                PrintT(context,  
                    f"[AutoCoffeeLite] Failed to parse custom_action_param as JSON: {e}. "  
                    f"Raw value: {argv.custom_action_param!r}"  
                )  

        for count in range(make_count):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)
            PrintT(context, "coffee.making", count + 1, make_count)

            # Step 1: 选择关卡
            PrintT(context, "coffee.step_wait_start")
            while True:
                if context.tasker.stopping:
                    return CustomAction.RunResult(success=False)
                img = get_image(controller)
                start_result = context.run_recognition("MakeCoffeeStart", img)
                if start_result and start_result.hit:
                    while True:
                        if context.tasker.stopping:
                            return CustomAction.RunResult(success=False)
                        if sys.platform == "android":
                            _android_scroll_stage_list(controller)
                        else:
                            context.run_action("MakeCoffeeScrollToTop")
                        time.sleep(1)
                        img = get_image(controller)
                        target_result = context.run_recognition(
                            "MakeCoffeeTargetCoffeeMaster", img
                        )
                        if target_result and target_result.hit:
                            break

                    click_rect_multiple(
                        controller,
                        [
                            target_result.box.x,
                            target_result.box.y,
                            target_result.box.w,
                            target_result.box.h,
                        ],
                    )
                    img = get_image(controller)
                    start_result = context.run_recognition("MakeCoffeeStart", img)
                    if not (start_result and start_result.hit):
                        time.sleep(check_freq)
                        continue

                    PrintT(context, "coffee.step_start_click")
                    click_rect_multiple(
                        controller,
                        [
                            start_result.box.x,
                            start_result.box.y,
                            start_result.box.w,
                            start_result.box.h,
                        ],
                    )
                    time.sleep(3)
                    break
                time.sleep(check_freq)
            

            # Step 2: 制作三道菜
            PrintT(context, "coffee.step_making_dishes")

            make_croissant(context)
            make_cake(context)
            make_bread(context)

            # Step 3: 达成营业额
            PrintT(context, "coffee.step_wait_star")
            start_time = time.time()
            exit_roi = EXIT_ROI
            while True:
                if context.tasker.stopping:
                    return CustomAction.RunResult(success=False)
                if time.time() - start_time > timeout:
                    return CustomAction.RunResult(success=False)
                img = get_image(controller)
                star_result = context.run_recognition("MakeCoffeeStar", img)
                if star_result and star_result.hit:
                    PrintT(context, "coffee.step_star_click")
                    click_exit_button(context, controller, img, exit_roi)
                    time.sleep(1)
                    break
                time.sleep(2)

            # Step 4: 点击领取
            PrintT(context, "coffee.step_wait_claim")
            if not wait_and_claim(context, controller, check_freq, timeout=timeout):
                logger.warning("AutoCoffeeLite wait_and_claim failed or timed out")
                return CustomAction.RunResult(success=False)

            PrintT(context, "coffee.round_finished")
            if sys.platform != "android":
                # Android 领取后直接回到选择关卡页面；不发送 F（TouchKeyMap 会把 F
                # 映射成世界交互点 (885,389)，在选关页上会误点）。
                press_key_f(controller)

            time.sleep(2)
            PrintT(context, "coffee.iteration_done")

        PrintT(context, "coffee.all_done")
        return CustomAction.RunResult(success=True)
