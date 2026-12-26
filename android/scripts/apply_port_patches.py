#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply the Android port patches to the MaaNTE source tree.

The script is intentionally idempotent: running it twice is a no-op.  It is
kept next to the Android host so an upstream sync can be followed by
``python android/scripts/apply_port_patches.py`` instead of hand-editing the
same files again.

Patches:
  * add an ``Adb`` controller for MaaFwApp and expose the touch/OCR tasks on it
  * make the agent entry point skip the desktop venv/pip bootstrap on Android
  * make Windows-only custom actions import (and fail) gracefully on Android
  * route the piano action through the Maa controller so Android key injection
    can be used
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AGENT = ROOT / "agent"
ASSETS = ROOT / "assets"
LOCALES = ASSETS / "resource" / "locales" / "interface"
TASKS = ASSETS / "resource" / "tasks"

# Tasks that depend on desktop-only facilities (WASAPI loopback, pktmon/pcap,
# a physical keyboard being polled, or a Win32 window).  They stay in the
# project so desktop users keep them, but they are not advertised on Android.
DESKTOP_ONLY_TASKS = {
    "OnlineMapNavigation.json",
    "SoundDodge.json",
    "AutoFScroll.json",
    "AutonomousDrivingDataset.json",
}

# These tasks are built around a real keyboard layout (piano notes, Tetris
# move/rotate/drop keys, volleyball hotkeys, desktop text-editing Delete).
# They stay available on desktop but are not advertised on Android until a
# calibrated touch/gamepad layout exists.  Android BagelSpam uses its own
# BagelSpamAndroid task (no Delete key needed).
ANDROID_DISABLED_TASKS = {
    "AutoPlay.json",
    "Tetris.json",
    "BagelSpam.json",
    "Volleyball.json",
    "VolleyballWeekly.json",
    "NewVolleyball.json",
    # PinkPawHeist is Win32 SendInput based (mouse + keyboard); the Android
    # adapter is not implemented yet.
    "PinkPawHeist.json",
    # Fountain check-in includes a minigame/story flow that is not ported.
    "FountainCheckin.json",
    # Real-time assist polls the desktop window/HUD and uses desktop
    # shortcuts; the Android port is not verified and currently misbehaves.
    "RealTime.json",
    # Character city-ability recording walks the character UI with desktop
    # templates; the Android layout differs and the task is not usable yet.
    "SyncCharacterAbilityCityAbility.json",
    # Legacy BidKing (自动拍卖之王) task was removed from the project and its
    # function is covered by BidKingGiveUp/Hammer/Income. Keep the file name
    # here so an upstream sync that reintroduces it stays desktop-only.
    "BidKing.json",
    # Fish.json (legacy Fish + desktop FishNew) stays desktop-only; Android
    # uses its own FishNewAndroid task so the touch/OCR overrides never apply
    # when FishNew runs on Win32.
    "Fish.json",
    # Not ported / not verified on Android yet: keep them desktop-only so the
    # Android task page marks them unsupported until each has a touch/OCR port.
    "MakeCoffee.json",
    "MakeCoffeeLite.json",
    "MakeTomatoJuice.json",
    "PickWallet.json",
    "PukaLand.json",
    "Touch.json",
    "WitchDivination.json",
}

SCENE_INTERFACE = (
    ASSETS / "resource" / "base" / "pipeline" / "Interface" / "Scene" / "Scene.json"
)
SCENE_MENU = ASSETS / "resource" / "base" / "pipeline" / "SceneManager" / "SceneMenu.json"
INTERFACE_MENU = (
    ASSETS / "resource" / "base" / "pipeline" / "Interface" / "Scene" / "SceneMenu.json"
)
SCENE_STATUS = ASSETS / "resource" / "base" / "pipeline" / "Interface" / "Scene" / "Status.json"
SCENE_WORLD = ASSETS / "resource" / "base" / "pipeline" / "SceneManager" / "SceneWorld.json"
SCENE_CITY_TYCOON = (
    ASSETS / "resource" / "base" / "pipeline" / "SceneManager" / "SceneCityTycoon.json"
)
FURNITURE_PIPELINE = (
    ASSETS / "resource" / "base" / "pipeline" / "Furniture" / "Furniture.json"
)

# OCR-only startup/login interface nodes.  The Android client does not accept
# keyboard input, and the old fallback (Esc -> top-right tap) spammed the map
# button while the game was still checking resources or logging in.  These
# nodes wait on the actual on-screen text and only then advance the flow.
SCENE_OCR_NODES = '''    "SceneStartupLogo": {
        "desc": "启动 HOTTA STUDIO Logo（OCR 等待，不做退出操作）",
        "recognition": "OCR",
        "roi": [380, 200, 560, 240],
        "expected": ["HOTTA", "STUDIO"],
        "threshold": 0.3,
        "pre_delay": 0,
        "post_delay": 1000,
        "rate_limit": 0,
        "next": ["SceneStartupLogo", "__ScenePrivateNextTrue"]
    },
    "SceneStartupNotice": {
        "desc": "健康游戏忠告（OCR 等待，不做退出操作）",
        "recognition": "OCR",
        "roi": [300, 180, 680, 320],
        "expected": ["健康游戏忠告", "抵制不良游戏", "适度游戏益脑", "合理安排时间"],
        "threshold": 0.3,
        "pre_delay": 0,
        "post_delay": 1000,
        "rate_limit": 0,
        "next": ["SceneStartupNotice", "__ScenePrivateNextTrue"]
    },
    "SceneStartupVerify": {
        "desc": "资源校验/更新中（OCR 等待，不做退出操作）",
        "recognition": "OCR",
        "roi": [1000, 630, 270, 80],
        "expected": ["资源校验", "校验中", "资源校驗", "校驗中", "更新中", "检查更新", "檢查更新"],
        "threshold": 0.3,
        "pre_delay": 0,
        "post_delay": 1000,
        "rate_limit": 0,
        "next": ["SceneStartupVerify", "__ScenePrivateNextTrue"]
    },
    "SceneStartupUpdateDownload": {
        "desc": "更新下载基础资源/资源更新完成提示（OCR 等待，不做退出操作）",
        "recognition": "OCR",
        "roi": [0, 640, 1280, 80],
        "expected": ["正在下载", "下载基础资源", "支持后台更新", "支持後台更新", "资源更新", "正在更新", "正在下載"],
        "threshold": 0.5,
        "pre_delay": 0,
        "post_delay": 1500,
        "rate_limit": 0,
        "next": ["SceneStartupUpdateDownload", "__ScenePrivateNextTrue"]
    },
    "SceneStartupRestartRequired": {
        "desc": "更新完成弹窗「需要重启应用」→ 点击重启按钮",
        "recognition": "OCR",
        "roi": [300, 260, 680, 140],
        "expected": ["需要重启应用", "需要重啟應用", "需要重启游戏", "需要重啟遊戲", "(?i)Restart\\\\s+required", "再起動が必要", "재시작 필요"],
        "threshold": 0.5,
        "action": "Click",
        "target": [635, 482],
        "pre_delay": 0,
        "post_delay": 2500,
        "rate_limit": 0
    },
    "SceneLoginContinue": {
        "desc": "登录页：识别「进入游戏」，Android 点击屏幕正中央",
        "recognition": "OCR",
        "roi": [400, 550, 480, 140],
        "expected": ["进入游戏", "進入遊戲", "Start", "GAME", "Game", "ゲーム開始", "게임 시작"],
        "threshold": 0.3,
        "action": "Custom",
        "custom_action": "click_override",
        "custom_action_param": {
            "android_target": [600, 320, 80, 80]
        },
        "pre_delay": 0,
        "post_delay": 1000,
        "rate_limit": 0,
        "next": [
            "__ScenePrivateAnyEnterWorldSuccess",
            "[JumpBack]SceneLoginAccount",
            "[JumpBack]SceneLoadingType2"
        ]
    },
    "SceneLoginAccount": {
        "desc": "账号选择弹窗：只识别「登录」按钮，ROI 排除「其他登录方式」",
        "recognition": "OCR",
        "roi": [425, 381, 429, 46],
        "expected": ["登录", "登錄", "Log in", "Login", "ログイン", "로그인"],
        "threshold": 0.3,
        "action": "Click",
        "pre_delay": 0,
        "post_delay": 1000,
        "rate_limit": 0,
        "next": [
            "__ScenePrivateAnyEnterWorldSuccess",
            "[JumpBack]SceneLoadingType2",
            "[JumpBack]SceneStartupVerify",
            "[JumpBack]SceneLoginContinue"
        ]
    }'''


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def replace_once(text: str, old: str, new: str, path: Path) -> str:
    if new in text:
        return text
    if old not in text:
        raise SystemExit(f"patch anchor not found in {path}:\n{old[:200]}")
    return text.replace(old, new, 1)


def patch_main() -> None:
    path = AGENT / "main.py"
    text = read(path)
    text = replace_once(
        text,
        "logger = setup_logger()\n",
        'logger = setup_logger()\nIS_ANDROID = sys.platform == "android" or hasattr(sys, "getandroidapilevel")\n',
        path,
    )
    text = replace_once(
        text,
        '''def _check_game_resolution():
    """连接控制器后检测游戏窗口分辨率"""
    from utils.win32_process import find_window_by_process, get_client_size
''',
        '''def _check_game_resolution():
    """连接控制器后检测游戏窗口分辨率"""
    if not sys.platform.startswith("win"):
        if IS_ANDROID:
            screen.update_screen_size(screen.BASELINE_WIDTH, screen.BASELINE_HEIGHT)
        return
    from utils.win32_process import find_window_by_process, get_client_size
''',
        path,
    )
    text = replace_once(
        text,
        "    check_and_install_dependencies()\n\n    if is_dev_mode:",
        '''    if IS_ANDROID:
        logger.info("Android 环境：跳过 pip 依赖安装，使用打包内置运行时")
        screen.update_screen_size(screen.BASELINE_WIDTH, screen.BASELINE_HEIGHT)
    else:
        check_and_install_dependencies()

    if is_dev_mode:''',
        path,
    )
    # interface.json is JSONC in this project (comments + trailing commas).
    # The desktop build never parses it here, but the Android agent does at
    # startup and would otherwise log a JSONDecodeError every run.
    if "raw = _re.sub" not in text:
        text = replace_once(
            text,
            '''    try:
        with open(target_path, "r", encoding="utf-8") as f:
            interface_data = json.load(f)
            return interface_data.get("version", "unknown")
''',
            '''    try:
        with open(target_path, "r", encoding="utf-8") as f:
            raw = f.read()
        import re as _re

        raw = _re.sub(r"(?m)^\\s*//.*$", "", raw)
        raw = _re.sub(r",\\s*([}\\]])", r"\\1", raw)
        interface_data = json.loads(raw)
        return interface_data.get("version", "unknown")
''',
            path,
        )
    write(path, text)


def patch_keyboard() -> None:
    path = AGENT / "custom" / "action" / "auto_piano" / "maa_keyboard.py"
    text = read(path)
    text = replace_once(
        text,
        "import ctypes\nimport time\n",
        "import ctypes\nimport sys\nimport time\n",
        path,
    )
    text = replace_once(
        text,
        "user32 = ctypes.windll.user32\n",
        'user32 = ctypes.windll.user32 if sys.platform == "win32" else None\n',
        path,
    )
    text = replace_once(
        text,
        '''        if self.controller is not None:
            if not self.controller.connected:
                raise RuntimeError("Maa keyboard controller is not connected.")
            logger.info("自动演奏使用当前 Maa 控制器发送按键。")
            return

        for title in WINDOW_TITLES:
''',
        '''        if self.controller is not None:
            if not self.controller.connected:
                raise RuntimeError("Maa keyboard controller is not connected.")
            logger.info("自动演奏使用当前 Maa 控制器发送按键。")
            return

        if user32 is None:
            raise RuntimeError(
                "Auto piano without a Maa controller is only available on Windows."
            )

        for title in WINDOW_TITLES:
''',
        path,
    )
    write(path, text)


def patch_mouse_move_android() -> None:
    """Keep relative camera movement on the touch path after an upstream sync.

    ``mouse_relative_move`` is the only generic dx/dy look action.  On Android
    it must become a one-finger drag, never a tap and never a desktop
    post_relative_move.  The branch is committed in the fork; this patch makes
    the apply script restore it if upstream replaces the file.
    """
    path = AGENT / "custom" / "action" / "Movement" / "mouse_move.py"
    text = read(path)
    if 'sys.platform == "android"' in text:
        return
    if "import sys" not in text:
        text = replace_once(
            text,
            "import json\nimport time\n",
            "import json\nimport sys\nimport time\n",
            path,
        )
    if "from ..Common.utils import look_relative" not in text:
        text = replace_once(
            text,
            "from maa.agent.agent_server import AgentServer\n",
            "from ..Common.utils import look_relative\n\n"
            "from maa.agent.agent_server import AgentServer\n",
            path,
        )
    old = """        if steps < 1:
            steps = 1

        step_x = dx / steps
"""
    new = '''        if steps < 1:
            steps = 1

        if sys.platform == "android":
            # dx/dy look -> touch drag at (640,360), contact 7.
            look_relative(controller, dx, dy, steps, max(0.1, step_delay * steps))
            if align and (dx != 0 or dy != 0):
                if context.tasker.stopping:
                    return CustomAction.RunResult(success=False)
                controller.post_key_down(_KEY_W).wait()
                time.sleep(_ALIGN_DURATION)
                controller.post_key_up(_KEY_W).wait()
            return CustomAction.RunResult(success=True)

        step_x = dx / steps
'''
    if old not in text:
        raise SystemExit(f"mouse_move Android anchor not found in {path}")
    write(path, text.replace(old, new, 1))


def patch_piano_player() -> None:
    path = AGENT / "custom" / "action" / "auto_piano" / "player.py"
    text = read(path)
    text = replace_once(
        text,
        "import time\nfrom dataclasses import dataclass\n",
        "import sys\nimport time\nfrom dataclasses import dataclass\n",
        path,
    )
    if "use_controller =" not in text:
        text = replace_once(
            text,
            '        if settings.instrument == "guitar":\n',
            '        use_controller = settings.instrument == "guitar" or sys.platform == "android"\n'
            '        # Android 没有 Win32 消息循环，钢琴同样走 Maa 控制器的按键注入。\n'
            '        if use_controller:\n',
            path,
        )
    write(path, text)


def patch_sound_listener() -> None:
    path = AGENT / "custom" / "action" / "SoundTrigger" / "SoundListener.py"
    text = read(path)
    text = replace_once(
        text,
        "import librosa\nimport numpy as np\nimport soundcard as sc\n",
        '''try:
    import librosa
except Exception:  # audio loopback is unavailable on Android; keep the task importable
    librosa = None

import numpy as np

try:
    import soundcard as sc
except Exception:
    sc = None
''',
        path,
    )
    text = replace_once(
        text,
        "        self._running = threading.Event()\n",
        '''        if sc is None or librosa is None:
            raise RuntimeError(
                "SoundTrigger requires WASAPI loopback (soundcard), which is not available on Android."
            )

        self._running = threading.Event()
''',
        path,
    )
    write(path, text)


def discover_action_modules() -> list[str]:
    """Return every action module that registers a CustomAction/Recognition.

    Upstream mostly uses ``from .x import *``, but a few modules use an explicit
    import (for example ``from .BidKing.place_bid import PlaceBid``).  The old
    wildcard-only scan silently dropped those modules on Android.  Scanning the
    decorators keeps the loader correct for both styles and for fork-only files.
    """
    action_root = AGENT / "custom" / "action"
    modules: set[str] = set()
    for path in action_root.rglob("*.py"):
        if path.name == "__init__.py":
            continue
        text = read(path)
        if (
            "@AgentServer.custom_action" not in text
            and "@AgentServer.custom_recognition" not in text
        ):
            continue
        module = ".".join(path.relative_to(action_root).with_suffix("").parts)
        modules.add(module)
    return sorted(modules)


def patch_action_init() -> None:
    path = AGENT / "custom" / "action" / "__init__.py"
    text = read(path)
    marker = "\n__all__ = ["
    if marker not in text:
        raise SystemExit(f"__all__ marker missing in {path}")
    imports, rest = text.split(marker, 1)
    if "importlib" not in imports:
        modules = re.findall(r"^from \.([\w.]+) import .+$", imports, flags=re.MULTILINE)
        for module in discover_action_modules():
            if module not in modules:
                modules.append(module)
        if not modules:
            raise SystemExit(f"no action imports found in {path}")
        block = '''import importlib

from utils.logger import logger

# Import each action module independently: a desktop-only dependency must not
# take down every other custom action on Android.
_MODULES = [
'''
        block += "".join(f'    "{module}",\n' for module in modules)
        # Upstream's explicit (non-wildcard) imports are not covered by the
        # regex above; keep them so BidKing's custom action is registered.
        for _extra in (
            "BidKing.place_bid",
            "BidKing.collect_income",
            "BidKing.scroll_hobbies",
        ):
            if f'"{_extra}"' not in block:
                block += f'    "{_extra}",\n'
        block += ''']

for _module_name in _MODULES:
    try:
        _module = importlib.import_module(f".{_module_name}", __name__)
    except Exception as _exc:  # noqa: BLE001 - report and keep the remaining actions alive
        logger.warning("跳过无法加载的自定义动作模块 %s: %s", _module_name, _exc)
        continue
    for _name in dir(_module):
        if not _name.startswith("_"):
            globals()[_name] = getattr(_module, _name)
'''
        text = block + marker + rest
    else:
        # Already patched: keep the list in sync with newly added modules.
        match = re.search(r"(_MODULES = \[\n)(.*?)(\n\])", text, flags=re.DOTALL)
        if match:
            existing = set(re.findall(r'"([\w.]+)"', match.group(2)))
            additions = [
                module for module in discover_action_modules() if module not in existing
            ]
            if additions:
                body = match.group(2)
                if not body.endswith("\n"):
                    body += "\n"
                body += "".join(f'    "{module}",\n' for module in additions)
                text = text[: match.start(2)] + body + text[match.start(3) + 1 :]
    # Keep __all__ honest when a module was skipped.
    filter_line = "\n__all__ = [name for name in __all__ if name in globals()]\n"
    if filter_line.strip() not in text:
        text = text.rstrip() + filter_line
    write(path, text)


def patch_interface() -> None:
    path = ASSETS / "interface.json"
    text = read(path)
    if '"name": "Android"' not in text:
        text = replace_once(
            text,
            '    "controller": [\n',
            '''    "controller": [
        {
            "name": "Android",
            "label": "$controller_android_label",
            "type": "Adb"
        },
''',
            path,
        )
    # Android cannot decode .ico; the PNG lives next to interface.json.
    text = text.replace('"icon": "logo.ico"', '"icon": "logo.png"')
    # Android-only auction tasks must be in the import list, otherwise
    # ProjectLoader never sees their task JSON.
    for name in (
        "resource/tasks/BidKingGiveUp.json",
        "resource/tasks/BidKingIncome.json",
        "resource/tasks/BidKingHammer.json",
    ):
        if f'"{name}"' not in text:
            anchor = '"resource/tasks/WithdrawMoney.json",'
            if anchor not in text:
                raise SystemExit(f"WithdrawMoney import anchor not found in {path}")
            text = text.replace(anchor, anchor + f'\n        "{name}",', 1)
    # Android-only City Hobbies tasks (都市闲趣).
    for name in (
        "resource/tasks/FishNewAndroid.json",
        "resource/tasks/LogisticsDispatch.json",
        "resource/tasks/BagelSpamAndroid.json",
    ):
        if f'"{name}"' not in text:
            anchor = '"resource/tasks/Fish.json",'
            if anchor not in text:
                raise SystemExit(f"Fish import anchor not found in {path}")
            text = text.replace(anchor, anchor + f'\n        "{name}",', 1)
    write(path, text)


def patch_locales() -> None:
    labels = {
        "zh_cn": ("安卓", "启动游戏", "启动《异环》并等待进入游戏",
                  "按键测试", "依次打开各界面并退出，用于验证 Android 按键映射", "测试"),
        "zh_tw": ("安卓", "啟動遊戲", "啟動《異環》並等待進入遊戲",
                  "按鍵測試", "依序開啟各介面並退出，用於驗證 Android 按鍵映射", "測試"),
        "en_us": ("Android", "Start game", "Launch Neverness to Everness and wait for it to load",
                  "Key test", "Open each menu and close it to verify the Android key mapping", "Test"),
        "ja_jp": ("Android", "ゲーム起動", "『Neverness to Everness』を起動して読み込みを待つ",
                  "キーテスト", "各メニューを開いて閉じ、Android のキー割り当てを確認します", "テスト"),
        "ko_kr": ("Android", "게임 시작", "Neverness to Everness를 실행하고 로딩을 기다립니다",
                  "키 테스트", "각 메뉴를 열고 닫아 Android 키 매핑을 확인합니다", "테스트"),
    }
    for lang, (label, task_label, task_desc, key_label, key_desc, group_label) in labels.items():
        path = LOCALES / f"{lang}.json"
        text = read(path)
        if '"controller_android_label"' not in text:
            # Insert after the opening brace so it is valid regardless of the
            # surrounding key order; the file is normal UTF-8 JSON.
            text = text.replace(
                "{\n", f'{{\n    "controller_android_label": "{label}",\n', 1
            )
        if '"task_start_game_label"' not in text:
            text = text.replace(
                "{\n",
                f'{{\n    "task_start_game_label": "{task_label}",\n'
                f'    "task_start_game_desc": "{task_desc}",\n',
                1,
            )
        if '"task_key_test_label"' not in text:
            text = text.replace(
                "{\n",
                f'{{\n    "task_key_test_label": "{key_label}",\n'
                f'    "task_key_test_desc": "{key_desc}",\n'
                f'    "group.Test.label": "{group_label}",\n',
                1,
            )
        write(path, text)


def patch_scene_ocr() -> None:
    """Add OCR-only startup/login interface nodes and wire them in.

    The private SceneManager nodes still keep their desktop template checks;
    these public nodes run first and handle the Android screens that have no
    keyboard equivalent (resource verification, login, account selection).
    """
    path = SCENE_INTERFACE
    text = read(path)

    if '"SceneLoginAccount"' not in text:
        root = text.rfind("}")
        head = text[:root].rstrip()
        if not head.endswith(","):
            head += ","
        text = head + "\n" + SCENE_OCR_NODES + "\n}\n"

    block_start = text.index('"SceneAnyEnterWorld"')
    block_end = text.index('"SceneLoadingType1"', block_start)
    block = text[block_start:block_end]
    if '"[JumpBack]SceneStartupLogo"' not in block:
        match = re.search(
            r'"next"\s*:\s*\[.*?\n\s*\]', block, flags=re.DOTALL
        )
        if not match:
            raise SystemExit(f"SceneAnyEnterWorld next list not found in {path}")
        new_next = '''"next": [
            "[JumpBack]__SceneCheckOSD",
            "__ScenePrivateMenuListEnterWorld",
            "__ScenePrivateMiniWorldEnterWorld",
            "__ScenePrivateAnyEnterWorldSuccess",
            "[JumpBack]SceneStartupRestartRequired",
            "[JumpBack]SceneStartupLogo",
            "[JumpBack]SceneStartupNotice",
            "[JumpBack]SceneStartupUpdateDownload",
            "[JumpBack]SceneStartupVerify",
            "[JumpBack]SceneLoginAccount",
            "[JumpBack]SceneLoginContinue",
            "[JumpBack]__ScenePrivateLogin",
            "[JumpBack]SceneLoadingType1",
            "[JumpBack]SceneLoadingType2",
            "[JumpBack]SceneClickCloseButton",
            "[JumpBack]__ScenePrivateAnyExit"
        ]'''
        block = block[: match.start()] + new_next + block[match.end():]
        text = text[:block_start] + block + text[block_end:]

    write(path, text)


def patch_startup_update_prompts() -> None:
    """Keep the update download / restart-required prompt nodes in patched trees."""
    path = SCENE_INTERFACE
    text = read(path)
    changed = False

    anchor = '    "SceneLoginContinue": {'
    additions = ""
    if '"SceneStartupUpdateDownload"' not in text:
        additions += '''    "SceneStartupUpdateDownload": {
        "desc": "更新下载基础资源/资源更新完成提示（OCR 等待，不做退出操作）",
        "recognition": "OCR",
        "roi": [0, 640, 1280, 80],
        "expected": ["正在下载", "下载基础资源", "支持后台更新", "支持後台更新", "资源更新", "正在更新", "正在下載"],
        "threshold": 0.5,
        "pre_delay": 0,
        "post_delay": 1500,
        "rate_limit": 0,
        "next": ["SceneStartupUpdateDownload", "__ScenePrivateNextTrue"]
    },
'''
    if '"SceneStartupRestartRequired"' not in text:
        additions += '''    "SceneStartupRestartRequired": {
        "desc": "更新完成弹窗「需要重启应用」→ 点击重启按钮",
        "recognition": "OCR",
        "roi": [300, 260, 680, 140],
        "expected": ["需要重启应用", "需要重啟應用", "需要重启游戏", "需要重啟遊戲", "(?i)Restart\\\\s+required", "再起動が必要", "재시작 필요"],
        "threshold": 0.5,
        "action": "Click",
        "target": [635, 482],
        "pre_delay": 0,
        "post_delay": 2500,
        "rate_limit": 0
    },
'''
    if additions:
        if anchor not in text:
            raise SystemExit(f"SceneLoginContinue anchor not found in {path}")
        text = text.replace(anchor, additions + anchor, 1)
        changed = True

    block_start = text.index('"SceneAnyEnterWorld"')
    block_end = text.index('"SceneLoadingType1"', block_start)
    block = text[block_start:block_end]
    if '"[JumpBack]SceneStartupRestartRequired"' not in block:
        marker = '            "[JumpBack]__SceneCheckOSD",\n'
        if marker in block:
            block = block.replace(
                marker,
                marker + '            "[JumpBack]SceneStartupRestartRequired",\n',
                1,
            )
            text = text[:block_start] + block + text[block_end:]
            changed = True
    block_start = text.index('"SceneAnyEnterWorld"')
    block_end = text.index('"SceneLoadingType1"', block_start)
    block = text[block_start:block_end]
    if '"[JumpBack]SceneStartupUpdateDownload"' not in block:
        marker = '            "[JumpBack]SceneStartupNotice",\n'
        if marker in block:
            block = block.replace(
                marker,
                marker + '            "[JumpBack]SceneStartupUpdateDownload",\n',
                1,
            )
            text = text[:block_start] + block + text[block_end:]
            changed = True

    start = text.find('"SceneLoadingType2": {')
    if start >= 0:
        end = text.find('"SceneClickBlankToExit"', start)
        block = text[start:end]
        if '"[JumpBack]SceneStartupRestartRequired"' not in block:
            old_next = '''        "next": [
            "SceneLoadingType2",
            "__ScenePrivateNextTrue"
        ]'''
            new_next = '''        "next": [
            "[JumpBack]SceneStartupRestartRequired",
            "SceneLoadingType2",
            "__ScenePrivateNextTrue"
        ]'''
            if old_next in block:
                text = text[:start] + block.replace(old_next, new_next, 1) + text[end:]
                changed = True

    if changed:
        write(path, text)


def patch_reconnect_dialog() -> None:
    """Dismiss the Android "与服务器重连失败" dialog and retry the flow.

    When the phone briefly loses its network the game parks on this dialog;
    the old flow only pressed Esc, which does nothing, so every task sat
    there.  Recognise the text and tap the 确认 button.
    """
    path = SCENE_INTERFACE
    text = read(path)
    if '"SceneReconnectFailed"' not in text:
        old_next = '            "[JumpBack]__SceneCheckOSD",\n'
        new_next = (
            '            "[JumpBack]__SceneCheckOSD",\n'
            '            "[JumpBack]SceneReconnectFailed",\n'
        )
        if old_next not in text:
            raise SystemExit(f"SceneAnyEnterWorld OSD anchor not found in {path}")
        text = text.replace(old_next, new_next, 1)
        node = '''    "SceneReconnectFailed": {
        "desc": "服务器重连失败弹窗：点击确认并重试登录",
        "recognition": "OCR",
        "roi": [280, 300, 720, 300],
        "expected": ["重连失败", "重新连接失败", "连接失败", "(?i)Reconnect failed"],
        "threshold": 0.7,
        "action": {
            "type": "Click",
            "param": {
                "target": [560, 480, 160, 60]
            }
        },
        "post_delay": 1500
    },
'''
        root = text.rfind("}")
        head = text[:root].rstrip()
        if not head.endswith(","):
            head += ","
        text = head + "\n" + node + "\n}\n"
    text = text.replace(
        '\n"[JumpBack]__ScenePrivateAnyExit"',
        '\n            "[JumpBack]__ScenePrivateAnyExit"',
    )
    write(path, text)


def patch_phone_menu_exit() -> None:
    """Use a touch outside the panel to close Android's phone menu.

    The scene node originally sent Esc, which is correct on desktop.  On
    Android the phone menu has no close button and Esc maps to the top-right
    area covered by the panel, so it would loop there forever.
    """
    path = SCENE_MENU
    text = read(path)
    if '"phone_menu_exit"' in text:
        return
    old = '''        "action": {
            "type": "ClickKey",
            "param": {
                "key": [
                    27
                ]
            }
        },'''
    new = '''        "action": {
            "type": "Custom",
            "param": {
                "custom_action": "phone_menu_exit"
            }
        },'''
    if old not in text:
        raise SystemExit(f"phone menu ClickKey anchor not found in {path}")
    text = text.replace(old, new, 1)
    write(path, text)


def patch_inworld_ocr() -> None:
    """Recognise the Android world HUD by OCR, not the desktop icon templates.

    The mobile top-right/quest icons differ enough from the PC templates that
    ``InWorld`` never matched (best NCC ~0.15/0.33), which made StartGame wait
    until the task timed out.  The HP numbers are only drawn on the world HUD
    (not on loading/login/menu screens), so an OCR regex is a stable fallback.
    """
    path = SCENE_STATUS
    text = read(path)
    if '"InWorldHp"' in text:
        return
    old = '''    "InWorld": {
        "desc": "在大世界界面",
        "recognition": {
            "type": "And",
            "param": {
                "all_of": [
                    "EscMenuButton",
                    "TasksMenuButton"
                ]
            }
        },
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },'''
    new = r'''    "InWorld": {
        "desc": "在大世界界面（桌面模板或 Android 血条 OCR）",
        "recognition": {
            "type": "Or",
            "param": {
                "any_of": [
                    "InWorldDesktop",
                    "InWorldHp",
                    "InWorldPing",
                    "InWorldUidPing"
                ]
            }
        },
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "InWorldDesktop": {
        "desc": "桌面端大世界模板",
        "recognition": {
            "type": "And",
            "param": {
                "all_of": [
                    "EscMenuButton",
                    "TasksMenuButton"
                ]
            }
        },
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "InWorldHp": {
        "desc": "大世界血条数字（Android OCR）",
        "recognition": "OCR",
        "roi": [580, 675, 220, 45],
        // @i18n-skip 血条数字，无需翻译
        "expected": ["\\d+\\s*/\\s*\\d+"],
        "threshold": 0.3,
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "InWorldUid": {
        "desc": "大世界左下角 UID（Android OCR）",
        "recognition": "OCR",
        "roi": [0, 675, 220, 45],
        "expected": ["UID"],
        "threshold": 0.3,
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "InWorldPing": {
        "desc": "大世界左下角延迟（Android OCR）",
        "recognition": "OCR",
        "roi": [105, 675, 170, 45],
        "expected": ["ms", "MS", "毫秒"],
        "threshold": 0.3,
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "InWorldUidPing": {
        "desc": "大世界左下角 UID+延迟组合（Android OCR，排除菜单）",
        "recognition": {
            "type": "And",
            "param": {
                "all_of": [
                    "InWorldUid",
                    "InWorldPing"
                ]
            }
        },
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },'''
    if old not in text:
        raise SystemExit(f"InWorld anchor not found in {path}")
    write(path, text.replace(old, new, 1))


def patch_city_tycoon_status_ocr() -> None:
    """Recognise the 都市大亨 screen on Android.

    The desktop template is an 80x80 icon in the top-left corner; the mobile
    city map has the title text there instead, so the template check failed
    and the scene flow fell back to Esc.  Keep the template and add an OCR
    fallback for the title.
    """
    path = SCENE_STATUS
    text = read(path)
    if '"InCityTycoonMenuOCR"' in text:
        return
    old = '''    "InCityTycoonMenu": {
        "desc": "在都市大亨菜单内",
        "recognition": {
            "type": "TemplateMatch",
            "param": {
                "roi": [
                    0,
                    0,
                    80,
                    80
                ],
                "template": "Common/Scene/SceneCityTycoon.png"
            }
        }
    },'''
    new = '''    "InCityTycoonMenu": {
        "desc": "在都市大亨菜单内（模板或 OCR）",
        "recognition": {
            "type": "Or",
            "param": {
                "any_of": [
                    "InCityTycoonMenuTemplate",
                    "InCityTycoonMenuOCR"
                ]
            }
        }
    },
    "InCityTycoonMenuTemplate": {
        "desc": "桌面端都市大亨菜单模板",
        "recognition": {
            "type": "TemplateMatch",
            "param": {
                "roi": [
                    0,
                    0,
                    80,
                    80
                ],
                "template": "Common/Scene/SceneCityTycoon.png"
            }
        },
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "InCityTycoonMenuOCR": {
        "desc": "都市大亨菜单 OCR（Android）",
        "recognition": "OCR",
        "roi": [0, 0, 1280, 200],
        "expected": ["都市大亨"],
        "threshold": 0.8,
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },'''
    if old not in text:
        raise SystemExit(f"InCityTycoonMenu anchor not found in {path}")
    write(path, text.replace(old, new, 1))


def patch_exploration_guide_status_ocr() -> None:
    """Recognise the Android 探索指南 screen by its title text.

    The desktop template is an 80x80 icon; the mobile screen uses a wide
    top-left title bar, so the template check failed and ClaimRewards kept
    pressing F1/Esc without ever entering the guide.
    """
    path = SCENE_STATUS
    text = read(path)
    if '"InExplorationGuideMenuOCR"' in text:
        return
    old = '''    "InExplorationGuideMenu": {
        "desc": "在探索指南菜单内",
        "recognition": {
            "type": "TemplateMatch",
            "param": {
                "roi": [
                    0,
                    0,
                    80,
                    80
                ],
                "template": "Common/Scene/SceneExplorationGuide.png"
            }
        }
    },'''
    new = '''    "InExplorationGuideMenu": {
        "desc": "在探索指南菜单内（模板或 OCR）",
        "recognition": {
            "type": "Or",
            "param": {
                "any_of": [
                    "InExplorationGuideMenuTemplate",
                    "InExplorationGuideMenuOCR"
                ]
            }
        }
    },
    "InExplorationGuideMenuTemplate": {
        "desc": "桌面端探索指南菜单模板",
        "recognition": {
            "type": "TemplateMatch",
            "param": {
                "roi": [
                    0,
                    0,
                    80,
                    80
                ],
                "template": "Common/Scene/SceneExplorationGuide.png"
            }
        },
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "InExplorationGuideMenuOCR": {
        "desc": "探索指南标题 OCR（Android）",
        "recognition": "OCR",
        "roi": [0, 0, 420, 100],
        "expected": ["探索指南"],
        "threshold": 0.8,
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },'''
    if old not in text:
        raise SystemExit(f"InExplorationGuideMenu anchor not found in {path}")
    write(path, text.replace(old, new, 1))


def patch_scene_blank_to_exit() -> None:
    """Dismiss "点击空白区域关闭" with a blank tap, not Android Esc.

    Esc maps to the top-right phone-menu button on the mobile HUD, so the old
    ClickKey 27 re-opened a panel instead of closing the reward popup.  The
    custom action taps a harmless blank point on Android and keeps Esc on
    desktop.
    """
    path = SCENE_INTERFACE
    text = read(path)
    start = text.index('"SceneClickBlankToExit"')
    end = text.index('"SceneClickCloseButton"', start)
    block = text[start:end]
    if '"scene_click_blank_to_exit"' in block:
        return
    old = '''        "action": "ClickKey",
        "key": 27
    },'''
    new = '''        "action": "Custom",
        "custom_action": "scene_click_blank_to_exit"
    },'''
    if old not in block:
        raise SystemExit(f"SceneClickBlankToExit action anchor not found in {path}")
    text = text[:start] + block.replace(old, new, 1) + text[end:]
    write(path, text)


def patch_scene_menu_status_ocr() -> None:
    """Add OCR fallbacks for shared menu statuses that still use PC templates.

    These are generic scene interfaces (battle pass and Scarborough Fair), not
    task-specific pipelines.  The desktop template stays as the first branch.
    """
    path = SCENE_STATUS
    text = read(path)

    if '"InBattlePassMenuOCR"' not in text:
        old = '''    "InBattlePassMenu": {
        "desc": "在环期赏令菜单内（第一页）",
        "recognition": {
            "type": "TemplateMatch",
            "param": {
                "roi": [
                    0,
                    0,
                    80,
                    80
                ],
                "template": "Common/Scene/SceneBattlePass.png"
            }
        }
    },'''
        new = '''    "InBattlePassMenu": {
        "desc": "在环期赏令菜单内（模板或 OCR）",
        "recognition": {
            "type": "Or",
            "param": {
                "any_of": [
                    "InBattlePassMenuTemplate",
                    "InBattlePassMenuOCR"
                ]
            }
        }
    },
    "InBattlePassMenuTemplate": {
        "desc": "桌面端环期赏令菜单模板",
        "recognition": {
            "type": "TemplateMatch",
            "param": {
                "roi": [
                    0,
                    0,
                    80,
                    80
                ],
                "template": "Common/Scene/SceneBattlePass.png"
            }
        },
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "InBattlePassMenuOCR": {
        "desc": "环期赏令标题 OCR（Android）",
        "recognition": "OCR",
        "roi": [0, 0, 420, 100],
        "expected": ["环期赏令", "環期賞令", "历练奖赏", "歷練獎賞"],
        "threshold": 0.7,
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },'''
        if old not in text:
            raise SystemExit(f"InBattlePassMenu anchor not found in {path}")
        text = text.replace(old, new, 1)

    if '"InScarboroughFairMenuOCR"' not in text:
        old = '''    "InScarboroughFairMenu": {
        "desc": "在斯卡布罗集市内",
        "recognition": {
            "type": "TemplateMatch",
            "param": {
                "roi": [
                    0,
                    0,
                    80,
                    80
                ],
                "template": "Common/Scene/SceneScarboroughFair.png"
            }
        }
    },'''
        new = '''    "InScarboroughFairMenu": {
        "desc": "在斯卡布罗集市内（模板或 OCR）",
        "recognition": {
            "type": "Or",
            "param": {
                "any_of": [
                    "InScarboroughFairMenuTemplate",
                    "InScarboroughFairMenuOCR"
                ]
            }
        }
    },
    "InScarboroughFairMenuTemplate": {
        "desc": "桌面端斯卡布罗集市菜单模板",
        "recognition": {
            "type": "TemplateMatch",
            "param": {
                "roi": [
                    0,
                    0,
                    80,
                    80
                ],
                "template": "Common/Scene/SceneScarboroughFair.png"
            }
        },
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "InScarboroughFairMenuOCR": {
        "desc": "斯卡布罗集市标题 OCR（Android）",
        "recognition": "OCR",
        "roi": [0, 0, 420, 100],
        // @i18n-skip 正则/英文标题不参与翻译
        "expected": ["斯卡布罗集市", "斯卡布羅集市", "(?i)Scarborough\\\\s*Fair"],
        "threshold": 0.7,
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },'''
        if old not in text:
            raise SystemExit(f"InScarboroughFairMenu anchor not found in {path}")
        text = text.replace(old, new, 1)

    write(path, text)


def patch_withdraw_money_android() -> None:
    """Long-press 一咖舍 at the Android city-map position.

    The desktop ROI starts at x=473; on the phone the 「一咖舍」 button sits
    around (405, 445), so the OCR never saw it and WithdrawMoney spun on the
    city menu.  Keep OCR first and add a fixed-coordinate long-press fallback
    for the stylised label.
    """
    path = (
        ASSETS
        / "resource"
        / "base"
        / "pipeline"
        / "WithdrawMoney"
        / "WithdrawMoney.json"
    )
    text = read(path)
    changed = False
    start = text.index('"WithdrawMoneyClickCafe": {')
    end = text.index('"WithdrawMoneyWithdraw": {', start)
    block = text[start:end]
    old_roi = '''                "roi": [
                    473,
                    434,
                    123,
                    101
                ],'''
    new_roi = '''                "roi": [
                    320,
                    380,
                    180,
                    140
                ],'''
    if old_roi in block:
        block = block.replace(old_roi, new_roi, 1)
        text = text[:start] + block + text[end:]
        changed = True

    start = text.index('"WithdrawMoneyEntrance": {')
    end = text.index('"WithdrawMoneyClickCafe": {', start)
    entrance = text[start:end]
    if '"WithdrawMoneyClickCafeFixed"' not in entrance:
        old_next = '            "WithdrawMoneyClickCafe",\n'
        new_next = (
            '            "WithdrawMoneyClickCafe",\n'
            '            "WithdrawMoneyClickCafeFixed",\n'
        )
        if old_next not in entrance:
            raise SystemExit(f"WithdrawMoneyEntrance anchor not found in {path}")
        entrance = entrance.replace(old_next, new_next, 1)
        fixed = '''    "WithdrawMoneyClickCafeFixed": {
        "desc": "长按一咖舍（Android 固定坐标兜底）",
        "recognition": "And",
        "all_of": [
            "InCityTycoonMenu"
        ],
        "action": "LongPress",
        "target": [
            360,
            395,
            90,
            90
        ],
        "duration": 100,
        "next": [
            "WithdrawMoneyWithdraw"
        ]
    },
'''
        text = text[:start] + entrance + fixed + text[end:]
        changed = True

    start = text.index('"WithdrawMoneyWithdraw": {')
    end = text.index('"确认收益": {', start)
    block = text[start:end]
    if '"withdraw_money_claim"' not in block:
        block = block.replace(
            '                "roi": [\n                    151,\n                    608,\n                    174,\n                    43\n                ],',
            '                "roi": [\n                    0,\n                    380,\n                    1280,\n                    340\n                ],',
            1,
        )
        block = block.replace(
            '        "action": "Click",\n        "next": [\n            "确认收益"\n        ]',
            '        "action": "Custom",\n        "custom_action": "withdraw_money_claim",\n        "next": [\n            "WithdrawMoneyExit"\n        ]',
            1,
        )
        text = text[:start] + block + text[end:]
        changed = True

    start = text.index('"确认收益": {')
    end = text.index('"WithdrawMoneyEnterItemList": {', start)
    block = text[start:end]
    old_confirm_roi = '                "roi": [\n                    540,\n                    589,\n                    198,\n                    44\n                ],'
    if old_confirm_roi in block:
        block = block.replace(
            old_confirm_roi,
            '                "roi": [\n                    200,\n                    260,\n                    880,\n                    360\n                ],',
            1,
        )
        text = text[:start] + block + text[end:]
        changed = True

    start = text.index('"WithdrawMoneyExit": {')
    end = text.index('}\n', start)
    block = text[start:end]
    if '"post_delay": 1000' not in block:
        block = block.replace('"post_delay": 0,', '"post_delay": 1000,', 1)
        text = text[:start] + block + text[end:]
        changed = True

    if changed:
        write(path, text)


def patch_close_button() -> None:
    """Remove the generic CloseButton step from the scene-enter flow.

    It matched the top-right menu/X icon and closed menus that tasks had just
    opened, so tasks looped "enter menu -> close menu".  Menus are closed by
    their scene-specific nodes or the Esc fallback; the close_button_click
    action remains available for explicit use.
    """
    for path in (SCENE_INTERFACE, SCENE_WORLD):
        text = read(path)
        new = re.sub(
            r'(?m)^\s*"\[JumpBack\]SceneClickCloseButton",\s*\n?',
            "",
            text,
        )
        if new != text:
            write(path, new)


def patch_close_button_action() -> None:
    """Use the Android upper-right inner-edge click for the top-right X."""
    path = SCENE_INTERFACE
    text = read(path)
    start = text.index('"SceneClickCloseButton"')
    end = text.index('"SceneStartupLogo"', start)
    block = text[start:end]
    if '"close_button_click"' in block:
        return
    old = '        "action": "Click"\n    },'
    new = (
        '        "action": "Custom",\n'
        '        "custom_action": "close_button_click"\n'
        '    },'
    )
    if old not in block:
        raise SystemExit(f"SceneClickCloseButton action anchor not found in {path}")
    block = block.replace(old, new, 1)
    text = text[:start] + block + text[end:]
    write(path, text)


def patch_furniture_android() -> None:
    """Adapt the furniture flow to the Android 都市大亨 / 房产 layout.

    The Android 房产 button sits at about (375, 266); the desktop ROI stopped
    just below the text, so the task never clicked it and kept re-entering the
    city menu.  The property screen's header icon also differs from the
    desktop template, so recognise the header text as a fallback.
    """
    path = FURNITURE_PIPELINE
    text = read(path)
    changed = False
    entrance_start = text.index('"FurnitureEntrance": {')
    entrance_end = text.index('"FurnitureClickHouseProperty": {', entrance_start)
    entrance = text[entrance_start:entrance_end]
    if '"FurnitureClickHousePropertyFixed"' not in entrance:
        old_next = '            "FurnitureClickHouseProperty",\n'
        new_next = (
            '            "FurnitureClickHouseProperty",\n'
            '            "FurnitureClickHousePropertyFixed",\n'
        )
        if old_next not in entrance:
            raise SystemExit(f"FurnitureEntrance next anchor not found in {path}")
        entrance = entrance.replace(old_next, new_next, 1)
        fixed_node = '''    "FurnitureClickHousePropertyFixed": {
        "desc": "点击房产（Android 固定坐标兜底）",
        "recognition": "And",
        "all_of": [
            "InCityTycoonMenu"
        ],
        "action": "Click",
        "target": [
            340,
            225,
            70,
            70
        ],
        "pre_wait_freezes": 200,
        "next": [
            "FurnitureChooseApartments"
        ]
    },
'''
        text = (
            text[:entrance_start]
            + entrance
            + fixed_node
            + text[entrance_end:]
        )
        changed = True

    start = text.index('"FurnitureClickHouseProperty"')
    end = text.index('"FurnitureChooseApartments": {', start)
    block = text[start:end]
    old_roi = '''        "roi": [
            274,
            272,
            117,
            71
        ],'''
    new_roi = '''        "roi": [
            280,
            210,
            200,
            110
        ],'''
    if old_roi in block:
        block = block.replace(old_roi, new_roi, 1)
        text = text[:start] + block + text[end:]
        changed = True

    start = text.index('"FurnitureChooseApartments": {')
    end = text.index('"FurnitureChooseWienerApartments": {', start)
    block = text[start:end]
    if '"FurnitureChooseApartmentsOCR"' not in block:
        old_rec = '''        "recognition": "TemplateMatch",
        "roi": [
            4,
            7,
            71,
            70
        ],
        "template": [
            "Furniture/FurnitureHousePropertyIcon.png"
        ],'''
        new_rec = '''        "recognition": {
            "type": "Or",
            "param": {
                "any_of": [
                    "FurnitureChooseApartmentsTemplate",
                    "FurnitureChooseApartmentsOCR"
                ]
            }
        },'''
        if old_rec not in block:
            raise SystemExit(f"FurnitureChooseApartments anchor not found in {path}")
        block = block.replace(old_rec, new_rec, 1)
        anchor_line = '        "anchor": "FurnitureApartmentsNext",'
        if anchor_line in block and '"pre_delay"' not in block:
            block = block.replace(
                anchor_line,
                anchor_line + '\n        "pre_delay": 600,',
                1,
            )
        block = block.rstrip() + "\n"
        subnodes = '''    "FurnitureChooseApartmentsTemplate": {
        "desc": "桌面端房产图标模板",
        "recognition": "TemplateMatch",
        "roi": [
            4,
            7,
            71,
            70
        ],
        "template": [
            "Furniture/FurnitureHousePropertyIcon.png"
        ],
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
    "FurnitureChooseApartmentsOCR": {
        "desc": "房产界面标题 OCR（Android）",
        "recognition": "OCR",
        "roi": [
            40,
            15,
            200,
            60
        ],
        "expected": [
            "房产"
        ],
        "threshold": 0.8,
        "pre_delay": 0,
        "post_delay": 0,
        "rate_limit": 0
    },
'''
        text = text[:start] + block + subnodes + "    " + text[end:]
        changed = True

    # The mobile client has a 一键领取 button at the bottom-right; the desktop
    # pipeline's scrollbar-strip click does nothing on Android.
    start = text.index('"FurnitureClickFurniture": {')
    end = text.index('"FurnitureOverview": {', start)
    block = text[start:end]
    if '"pre_delay"' not in block:
        block = block.replace(
            '        "recognition": "TemplateMatch",',
            '        "pre_delay": 2000,\n        "recognition": "TemplateMatch",',
            1,
        )
        text = text[:start] + block + text[end:]
        changed = True

    start = text.index('"FurnitureOverview": {')
    end = text.index('"FurnitureOverviewSwipe": {', start)
    block = text[start:end]
    old_overview_roi = '            1117,\n            103,\n            127,\n            49'
    if old_overview_roi in block:
        block = block.replace(
            old_overview_roi,
            '            1080,\n            90,\n            200,\n            70',
            1,
        )
        text = text[:start] + block + text[end:]
        changed = True
    # Keep FurnitureOverview's original 1s delay; the 3s wait belongs to the
    # 赋能总览 -> 一键领取 transition below.

    start = text.index('"FurnitureOverviewSwipe": {')
    end = text.index('"FurnitureOverviewPinkBackground": {', start)
    block = text[start:end]
    if '"一键领取"' not in block or '"recognition": "OCR"' not in block:
        new_block = '''"FurnitureOverviewSwipe": {
        "desc": "OCR 点击「一键领取」（Android）",
        "recognition": "OCR",
        "roi": [
            960,
            635,
            230,
            75
        ],
        "expected": [
            "一键领取",
            "一鍵領取",
            "一括受取",
            "일괄\\\\s*수령",
            "(?i)Claim\\\\s*All"
        ],
        "threshold": 0.7,
        "action": "Click",
        "pre_delay": 3000,
        "post_delay": 1500,
        "next": [
            "FurnitureClaimAction"
        ]
    },
    '''
        text = text[:start] + new_block + text[end:]
        changed = True
    elif '"pre_delay": 300,' in block:
        block = block.replace('"pre_delay": 300,', '"pre_delay": 3000,', 1)
        text = text[:start] + block + text[end:]
        changed = True

    if changed:
        write(path, text)


PIPELINE_FILES = sorted(
    (ASSETS / "resource" / "base" / "pipeline").rglob("*.json")
)
PINKPAW_PIPELINE = ASSETS / "resource" / "base" / "pipeline" / "PinkPawHeist.json"


def patch_pinkpaw_interact_click() -> None:
    """Click the OCR-recognised interaction item instead of pressing F.

    With many interaction entries the prompt stack shifts, so the fixed F
    point is wrong.  PinkPawHeist_OCR_Join already recognises "我要参加"; use
    that OCR box as the click target.
    """
    path = PINKPAW_PIPELINE
    text = read(path)
    start = text.index('"PinkPawHeist_OCR_Join": {')
    end = text.index('"PinkPawHeist_SkipStory_Join"', start)
    block = text[start:end]
    if '"ClickKey"' not in block:
        return
    old = '''        "action": {
            "type": "ClickKey",
            "param": {
                "key": 70
            }
        }'''
    new = '''        "action": {
            "type": "Click"
        }'''
    if old not in block:
        raise SystemExit(f"PinkPaw interact action anchor not found in {path}")
    block = block.replace(old, new, 1)
    text = text[:start] + block + text[end:]
    write(path, text)


def patch_pinkpaw_story_skip() -> None:
    """Use the shared RealTimeSkipStory click flow instead of Space.

    The PinkPawHeist-specific node matched the bottom advance icon and sent
    Space, which does not open the story-skip confirmation.  The shared
    RealTimeSkipStory/RealTimeSkipStoryDialog nodes already click the top-right
    skip button and confirm the dialog, so drop the Space node.
    """
    path = PINKPAW_PIPELINE
    text = read(path)
    if "PinkPawHeist_SkipStory_Join_Again" not in text:
        return
    text = re.sub(
        r'(?m)^\s*"\[JumpBack\]PinkPawHeist_SkipStory_Join_Again",\s*\n?',
        "",
        text,
    )
    start = text.index('"PinkPawHeist_SkipStory_Join_Again": {')
    start = text.rfind("\n", 0, start) + 1
    end = text.index('"PinkPawHeist_AfterStory": {', start)
    end = text.rfind("\n", 0, end) + 1
    text = text[:start] + text[end:]
    write(path, text)


def patch_scroll_actions() -> None:
    """Android has no mouse wheel; route every Scroll node through android_scroll.

    The action keeps the Windows path inside the custom action, so converting
    all pipeline files is safe: desktop still calls post_scroll.  This scans the
    whole pipeline tree instead of a hard-coded list so upstream additions are
    covered after a sync.
    """
    for path in PIPELINE_FILES:
        text = read(path)
        changed = False
        while True:
            match = re.search(
                r'(?m)^(\s*)"action"\s*:\s*"Scroll"\s*,', text
            )
            if not match:
                break
            # A Scroll node always carries target/dy within the same node block.
            # Bound the search so a malformed node cannot consume a neighbour.
            window = text[match.end() : match.end() + 1200]
            end_match = re.search(r"\n\s{4}\}", window)
            block = window[: end_match.start()] if end_match else window
            target = re.search(r'"target"\s*:\s*(\[[^\]]*\])', block, flags=re.S)
            dy = re.search(r'"dy"\s*:\s*(-?\d+)', block)
            if not target or not dy:
                # Leave unknown/new shapes for the audit script instead of
                # failing the whole patch run.
                break
            indent = match.group(1)
            replacement = (
                f'{indent}"action": "Custom",\n'
                f'{indent}"custom_action": "android_scroll",\n'
                f'{indent}"custom_action_param": {{\n'
                f'{indent}    "target": {target.group(1)},\n'
                f'{indent}    "dy": {dy.group(1)}\n'
                f'{indent}}},'
            )
            text = text[:match.start()] + replacement + text[match.end():]
            changed = True
        if changed:
            write(path, text)


ANDROID_TASKS_WITHOUT_CONTROLLER = {"Rhythm.json"}


def add_controller_to_tasks(path: Path, text: str, controllers: str) -> str:
    """Add a controller[] to task objects that have none (usually single-task files)."""
    if '"controller"' in text:
        return text
    return re.sub(
        r'^(\s*)"entry"\s*:\s*("[^"]*")\s*,?\s*$',
        rf'\1"entry": \2,\n\1"controller": {controllers},',
        text,
        flags=re.MULTILINE,
    )


def patch_old_fish_android_disabled() -> None:
    """Keep Android controller only on FishNew, not the legacy Fish task."""
    path = TASKS / "Fish.json"
    text = read(path)
    start = text.index('"name": "Fish"')
    end = text.index('"name": "FishNew"', start)
    block = text[start:end]
    if '"Android"' in block:
        block = re.sub(r'^\s*"Android",\s*$\n?', "", block, flags=re.MULTILINE)
        text = text[:start] + block + text[end:]
        write(path, text)


def patch_tasks() -> None:
    for path in sorted(TASKS.rglob("*.json")):
        text = read(path)
        disabled = path.name in DESKTOP_ONLY_TASKS or path.name in ANDROID_DISABLED_TASKS
        if disabled:
            if '"Android"' in text:
                text = re.sub(r'^\s*"Android",\s*$\n?', "", text, flags=re.MULTILINE)
            if path.name not in ("BagelSpam.json", "Volleyball.json", "VolleyballWeekly.json", "NewVolleyball.json"):
                text = add_controller_to_tasks(path, text, '["Win32", "Win32-Front"]')
            write(path, text)
            continue

        if path.name in ANDROID_TASKS_WITHOUT_CONTROLLER:
            text = add_controller_to_tasks(
                path, text, '["Android", "Win32", "Win32-Front"]'
            )
            write(path, text)
            continue

        if '"Android"' in text:
            continue
        match = re.search(r'^(\s*)"controller"\s*:\s*\[\s*$', text, flags=re.MULTILINE)
        if not match:
            continue
        indent = match.group(1)
        text = (
            text[: match.end()]
            + f'\n{indent}    "Android",'
            + text[match.end():]
        )
        write(path, text)


def main() -> None:
    patch_main()
    patch_keyboard()
    patch_mouse_move_android()
    patch_piano_player()
    patch_sound_listener()
    patch_action_init()
    patch_interface()
    patch_locales()
    patch_scene_ocr()
    patch_startup_update_prompts()
    patch_reconnect_dialog()
    patch_phone_menu_exit()
    patch_inworld_ocr()
    patch_city_tycoon_status_ocr()
    patch_exploration_guide_status_ocr()
    patch_scene_menu_status_ocr()
    patch_withdraw_money_android()
    patch_close_button()
    patch_close_button_action()
    patch_scene_blank_to_exit()
    patch_furniture_android()
    patch_scroll_actions()
    patch_pinkpaw_story_skip()
    patch_pinkpaw_interact_click()
    patch_old_fish_android_disabled()
    patch_tasks()
    print("Android port patches applied.")


if __name__ == "__main__":
    main()