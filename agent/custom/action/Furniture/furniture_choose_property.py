import json
import sys
import time

from maa.agent.agent_server import AgentServer
from maa.context import Context
from maa.custom_action import CustomAction

from utils.logger import logger

_TOP_RESET_COUNT = 1
_MAX_SCROLL_COUNT = 3
_SWIPE_DURATION_MS = 500
_SWIPE_DELAY_SEC = 0.1
_TOP_SWIPE_BEGIN = (40, 170)
_TOP_SWIPE_END = (160, 470)
_NEXT_SWIPE_BEGIN = (40, 470)
_NEXT_SWIPE_END = (160, 170)


def _screencap(controller):
    job = controller.post_screencap()
    job.wait()
    return controller.cached_image


def _box_to_rect(box):
    if isinstance(box, (list, tuple)):
        return list(box)
    return [box.x, box.y, box.w, box.h]


def _click_rect(controller, rect):
    cx = rect[0] + rect[2] // 2
    cy = rect[1] + rect[3] // 2
    controller.post_touch_move(cx, cy).wait()
    controller.post_touch_down(cx, cy).wait()
    time.sleep(0.05)
    controller.post_touch_up().wait()
    time.sleep(0.05)


def _swipe(controller, begin, end):
    controller.post_swipe(
        begin[0], begin[1], end[0], end[1], duration=_SWIPE_DURATION_MS
    ).wait()
    time.sleep(_SWIPE_DELAY_SEC)


def _parse_target(custom_action_param) -> str | None:
    if not custom_action_param:
        return None

    if isinstance(custom_action_param, str):
        try:
            params = json.loads(custom_action_param)
        except json.JSONDecodeError:
            return custom_action_param.strip() or None

        if isinstance(params, str):
            return params.strip() or None
        if isinstance(params, dict):
            target = params.get("target")
            if isinstance(target, str):
                return target.strip() or None
        return None

    if isinstance(custom_action_param, dict):
        target = custom_action_param.get("target")
        if isinstance(target, str):
            return target.strip() or None

    return None


@AgentServer.custom_action("furniture_choose_property")
class FurnitureChooseProperty(CustomAction):
    def run(
        self, context: Context, argv: CustomAction.RunArg
    ) -> CustomAction.RunResult:
        target = _parse_target(getattr(argv, "custom_action_param", None))
        if not target:
            logger.warning("furniture_choose_property missing target: %s", argv)
            return CustomAction.RunResult(success=False)

        controller = context.tasker.controller

        for _ in range(_TOP_RESET_COUNT):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)
            _swipe(controller, _TOP_SWIPE_BEGIN, _TOP_SWIPE_END)

        for scroll_index in range(_MAX_SCROLL_COUNT + 1):
            if context.tasker.stopping:
                return CustomAction.RunResult(success=False)

            image = _screencap(controller)
            result = context.run_recognition(target, image)
            if result and result.hit and result.box is not None:
                rect = _box_to_rect(result.box)
                logger.debug(
                    "furniture_choose_property target found: %s rect=%s",
                    target,
                    rect,
                )
                _click_rect(controller, rect)
                return CustomAction.RunResult(success=True)

            if scroll_index >= _MAX_SCROLL_COUNT:
                break

            logger.debug(
                "furniture_choose_property target not found, scroll next: %s step=%d",
                target,
                scroll_index + 1,
            )
            _swipe(controller, _NEXT_SWIPE_BEGIN, _NEXT_SWIPE_END)

        logger.warning("furniture_choose_property target not found: %s", target)
        if sys.platform == "android":
            # 手机端部分房产未解锁/不在房产列表中，而家具任务默认勾选全部 6 套。
            # 仅当当前仍停留在房产列表界面时才按「该房产不在列表」跳过，
            # 避免把界面异常或滑动失败当成未解锁房产静默吞掉。
            try:
                list_state = context.run_recognition(
                    "FurnitureChooseApartments", _screencap(controller)
                )
            except Exception as exc:
                logger.warning(
                    "furniture_choose_property: property list check failed: %s", exc
                )
                list_state = None
            if list_state and list_state.hit:
                logger.warning(
                    "furniture_choose_property: Android skip absent property %s "
                    "(may be locked or not listed); keep furniture loop running",
                    target,
                )
                return CustomAction.RunResult(success=True)
            logger.warning(
                "furniture_choose_property: Android property list screen not detected; "
                "treating as failure"
            )
        return CustomAction.RunResult(success=False)
