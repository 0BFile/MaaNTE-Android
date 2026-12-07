import sys

from .utils import click_rect, load_params

from maa.agent.agent_server import AgentServer
from maa.custom_action import CustomAction
from maa.context import Context
from utils.logger import logger


@AgentServer.custom_action("click_override")
class ClickOverride(CustomAction):
    def run(self, context: Context, argv: CustomAction.RunArg) -> CustomAction.RunResult:
        controller = context.tasker.controller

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
