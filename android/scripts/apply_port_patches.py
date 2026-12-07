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


def patch_action_init() -> None:
    path = AGENT / "custom" / "action" / "__init__.py"
    text = read(path)
    marker = "\n__all__ = ["
    if marker not in text:
        raise SystemExit(f"__all__ marker missing in {path}")
    imports, rest = text.split(marker, 1)
    if "importlib" not in imports:
        modules = re.findall(r"^from \.([\w.]+) import \*$", imports, flags=re.MULTILINE)
        if not modules:
            raise SystemExit(f"no wildcard imports found in {path}")
        block = '''import importlib

from utils.logger import logger

# Import each action module independently: a desktop-only dependency must not
# take down every other custom action on Android.
_MODULES = [
'''
        block += "".join(f'    "{module}",\n' for module in modules)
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
    write(path, text)


def patch_locales() -> None:
    labels = {
        "zh_cn": ("安卓", "启动游戏", "启动《异环》并等待进入游戏"),
        "zh_tw": ("安卓", "啟動遊戲", "啟動《異環》並等待進入遊戲"),
        "en_us": ("Android", "Start game", "Launch Neverness to Everness and wait for it to load"),
        "ja_jp": ("Android", "ゲーム起動", "『Neverness to Everness』を起動して読み込みを待つ"),
        "ko_kr": ("Android", "게임 시작", "Neverness to Everness를 실행하고 로딩을 기다립니다"),
    }
    for lang, (label, task_label, task_desc) in labels.items():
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
        write(path, text)


def patch_tasks() -> None:
    for path in sorted(TASKS.rglob("*.json")):
        if path.name in DESKTOP_ONLY_TASKS:
            continue
        text = read(path)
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
    patch_piano_player()
    patch_sound_listener()
    patch_action_init()
    patch_interface()
    patch_locales()
    patch_tasks()
    print("Android port patches applied.")


if __name__ == "__main__":
    main()