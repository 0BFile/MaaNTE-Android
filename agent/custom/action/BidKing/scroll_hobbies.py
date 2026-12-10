import sys
import time

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context

from utils.logger import logger


@AgentServer.custom_action("bidking_scroll_hobbies")
class BidKingScrollHobbies(CustomAction):
    """都市闲趣菜单上滑：从「粉爪大劫案」拖到「车辆赛事」上缘。

    不用 ``post_swipe``：它只发 down/up 两个点，游戏会把它当成点击，
    结果打开「粉爪大劫案」。这里用多次 ``post_touch_move`` 明确画出
    拖动轨迹（640,530 -> 640,218，约 500ms），和手指滑动一致。
    """

    BEGIN = (640, 530)
    END = (640, 218)
    STEPS = 18
    DURATION = 0.5

    def run(self, context: Context, _argv) -> CustomAction.RunResult:
        if sys.platform != "android":
            return CustomAction.RunResult(success=True)
        controller = context.tasker.controller
        x0, y0 = self.BEGIN
        x1, y1 = self.END
        try:
            controller.post_touch_down(x0, y0, 0).wait()
            time.sleep(0.05)
            for i in range(1, self.STEPS + 1):
                x = x0 + int(round((x1 - x0) * i / self.STEPS))
                y = y0 + int(round((y1 - y0) * i / self.STEPS))
                controller.post_touch_move(x, y, 0).wait()
                time.sleep(self.DURATION / self.STEPS)
            controller.post_touch_up(0).wait()
            time.sleep(0.4)
        except Exception as exc:  # noqa: BLE001 - report and fail the action
            logger.warning("bidking_scroll_hobbies: %s", exc)
            return CustomAction.RunResult(success=False)
        return CustomAction.RunResult(success=True)