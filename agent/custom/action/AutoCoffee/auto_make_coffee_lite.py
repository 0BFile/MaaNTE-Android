import sys
import time
import json

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context

from utils.maafocus import PrintT

from ..Common.utils import get_image, click_rect_multiple
from .utils import wait_and_claim, press_key_f, make_croissant, make_cake, make_bread

# 营业界面左上角退出按钮：Android 1280x720 后台图标在 x43..68,y21..50，
# 桌面版 [11,12,38,37] 在 Android 上点不到图标。
EXIT_ROI = [41, 19, 30, 34] if sys.platform == "android" else [11, 12, 38, 37]
# 选关列表滚动：Android 上 context.run_action("MakeCoffeeScrollToTop") 会因节点
# 没有识别结果（reco_id=0）被 AgentServer 回调直接判失败且不执行，改为直接滑动。
ANDROID_SCROLL_SWIPE = (110, 180, 110, 580, 300)


@AgentServer.custom_action("coffee_fail_android")
class AutoMakeCoffeeLiteFail(CustomAction):
    """平民版失败收尾：保持 success=False，让 MaaFramework 将任务标为 Failed。"""

    def run(
        self, context: Context, argv: CustomAction.RunArg
    ) -> CustomAction.RunResult:
        return CustomAction.RunResult(success=False)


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
                            x, y1, _, y2, duration = ANDROID_SCROLL_SWIPE
                            controller.post_swipe(x, y1, x, y2, duration).wait()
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
                    click_rect_multiple(controller, exit_roi)
                    time.sleep(1)
                    break
                time.sleep(2)

            # Step 4: 点击领取
            PrintT(context, "coffee.step_wait_claim")
            wait_and_claim(context, controller, check_freq)

            PrintT(context, "coffee.round_finished")
            if sys.platform != "android":
                # Android 领取后直接回到选择关卡页面；不发送 F（TouchKeyMap 会把 F
                # 映射成世界交互点 (885,389)，在选关页上会误点）。
                press_key_f(controller)

            time.sleep(2)
            PrintT(context, "coffee.iteration_done")

        PrintT(context, "coffee.all_done")
        return CustomAction.RunResult(success=True)
