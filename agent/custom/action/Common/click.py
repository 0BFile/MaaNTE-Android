"""Generic touch adapters for Windows-shaped pipeline actions.

* ``click_override``: absolute / OCR-box click -> tap (point move, not look).
* ``close_button_click``: top-right X -> tap on the inner edge.
* ``android_scroll``: mouse wheel -> vertical swipe (down/move/up).
* ``phone_menu_exit``: mobile phone panel has no X -> tap outside it.
* ``scene_click_blank_to_exit``: "点击空白区域关闭" -> tap blank instead of Esc.
* ``key_test``: diagnostic only; every ClickKey still goes through TouchKeyMap.
"""

import sys
import time

from .utils import click_rect, load_params

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context
from utils.logger import logger


@AgentServer.custom_action("click_override")
class ClickOverride(CustomAction):
    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        controller = context.tasker.controller

        # Absolute target / OCR box = point tap.  This is not a camera move;
        # camera look must go through Common.utils.look_relative().
        params = load_params(argv.custom_action_param)
        target = params.get("target")
        # Android's login screen advances on a tap in the middle of the
        # screen; the OCR text sits too low to be a reliable hit target.
        if sys.platform == "android" and params.get("android_target"):
            target = params.get("android_target")

        if isinstance(target, (list, tuple)) and len(target) == 4:
            click_rect(controller, target, 0.005)
            return CustomAction.RunResult(success=True)

        if argv.reco_detail is not None:
            click_rect(controller, argv.box, 0.005)
            return CustomAction.RunResult(success=True)

        logger.warning(
            "ClickOverride: no valid click target. "
            "custom_action_param=%r, target=%r",
            argv.custom_action_param,
            target,
        )
        return CustomAction.RunResult(success=False)


@AgentServer.custom_action("close_button_click")
class CloseButtonClick(CustomAction):
    """Click the top-right X.

    On Android the reliable touch point is inside the circle at its upper-right
    near the boundary, not the glyph center.  Desktop keeps the template-center
    click.
    """

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        controller = context.tasker.controller
        if argv.box is None:
            logger.warning("CloseButtonClick: no recognition box")
            return CustomAction.RunResult(success=False)
        box = argv.box
        if sys.platform == "android":
            cx = box.x + box.w // 2 + 11
            cy = box.y + box.h // 2 - 13
            cx = max(0, min(1279, cx))
            cy = max(0, min(719, cy))
            click_rect(controller, [cx - 2, cy - 2, 4, 4])
        else:
            click_rect(controller, [box.x, box.y, box.w, box.h])
        return CustomAction.RunResult(success=True)


@AgentServer.custom_action("android_scroll")
class AndroidScroll(CustomAction):
    """Mouse wheel -> touch swipe on Android.

    Windows pipeline Scroll nodes carry a target point and a dy value.  Android
    has no wheel event, so drag vertically at the target: dy > 0 (wheel up)
    swipes the finger down, dy < 0 swipes up.  Desktop keeps post_scroll.
    """

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        controller = context.tasker.controller
        params = load_params(argv.custom_action_param)
        target = params.get("target") or [640, 360]
        try:
            dy = int(params.get("dy", 0))
        except (TypeError, ValueError):
            dy = 0
        if sys.platform == "android":
            if dy == 0:
                # A zero wheel delta is not a gesture; do not send a stray
                # swipe that could pan a map or drag a slider.
                return CustomAction.RunResult(success=True)
            x = int(target[0]) + (int(target[2]) // 2 if len(target) >= 4 else 0)
            y = int(target[1]) + (int(target[3]) // 2 if len(target) >= 4 else 0)
            distance = min(420, max(150, abs(dy) // 4 or 180))
            if dy >= 0:
                y1, y2 = y - distance, y + distance
            else:
                y1, y2 = y + distance, y - distance
            # Keep the drag inside the 1280x720 virtual display.
            x = max(0, min(1279, x))
            y1 = max(0, min(719, y1))
            y2 = max(0, min(719, y2))
            controller.post_swipe(x, y1, x, y2, 300).wait()
        else:
            scroll = getattr(controller, "post_scroll", None)
            if scroll is not None:
                scroll(0, dy).wait()
            else:
                logger.warning("AndroidScroll: controller has no post_scroll")
        return CustomAction.RunResult(success=True)


@AgentServer.custom_action("key_test")
class KeyTest(CustomAction):
    """Open each world-menu shortcut, then close it with the default fallback.

    This is a diagnostic task for the Android touch map: every key opens its
    interface, waits briefly, and clicks the upper-right X (the same point as
    the Esc fallback).  It intentionally does not try to recognise each screen;
    the task's final next-step returns to the world through SceneAnyEnterWorld.
    """

    KEYS = [
        ("F1 exploration", 112),
        ("F2 battle pass", 113),
        ("F3 market", 114),
        ("F4 events", 115),
        ("F5 city tycoon", 116),
        ("B bag", 66),
        ("C characters", 67),
        ("J quests", 74),
        ("M map", 77),
        ("T quick item", 84),
        ("Enter chat", 13),
        ("Esc phone menu", 27),
    ]

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        controller = context.tasker.controller
        logger.info("KeyTest: %d keys", len(self.KEYS))
        for label, key in self.KEYS:
            if context.tasker.stopping:
                logger.info("KeyTest: stopped before %s", label)
                return CustomAction.RunResult(success=False)
            logger.info("KeyTest: open %s (vk=%d)", label, key)
            controller.post_key_down(key).wait()
            time.sleep(0.06)
            controller.post_key_up(key).wait()
            # Page-open animations need time; closing too early made the key test
            # look like a failure and could bounce between screens.
            time.sleep(3.0)
            # Let SceneAnyEnterWorld recognise and close this screen (X menus,
            # phone menu, loading, etc.).  Do not blindly click the X first:
            # when the screen is already the world, that point is the phone
            # menu button and would re-open the menu every time.
            try:
                context.run_task("SceneAnyEnterWorld")
            except Exception as exc:  # noqa: BLE001 - diagnostic task
                logger.warning("KeyTest: recover failed for %s: %s", label, exc)
            logger.info("KeyTest: closed %s", label)
        logger.info("KeyTest: done")
        return CustomAction.RunResult(success=True)


@AgentServer.custom_action("scene_click_blank_to_exit")
class SceneClickBlankToExit(CustomAction):
    """Dismiss a "点击空白区域关闭" popup with a touch.

    The desktop pipeline sent Esc.  On Android Esc is the top-right phone-menu
    button, so it re-opened a panel instead of closing the reward popup.  Tap a
    harmless blank point on the left side of the screen instead; desktop keeps
    the Esc key.
    """

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        controller = context.tasker.controller
        if sys.platform == "android":
            click_rect(controller, [240, 300, 120, 120], 0.01)
        else:
            controller.post_key_down(27).wait()
            controller.post_key_up(27).wait()
        return CustomAction.RunResult(success=True)


@AgentServer.custom_action("phone_menu_exit")
class PhoneMenuExit(CustomAction):
    """Close the Android phone/side menu by tapping outside its panel.

    The desktop menu is the Esc menu, so keep sending Esc there.  On Android
    the phone panel occupies the right side and has no close button; tapping
    the empty world area on the left is the reliable way back.
    """

    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        controller = context.tasker.controller
        if sys.platform == "android":
            click_rect(controller, [240, 300, 120, 120])
        else:
            controller.post_key_down(27).wait()
            controller.post_key_up(27).wait()
        return CustomAction.RunResult(success=True)
