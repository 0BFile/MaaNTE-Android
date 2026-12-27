import sys
import unittest
from importlib import import_module
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


def load_fish_prompt_module():
    agent_dir = Path(__file__).resolve().parents[1] / "agent"
    actions = agent_dir / "custom" / "action"
    for name, directory in (
        ("_fish_prompt_actions", actions),
        ("_fish_prompt_actions.Common", actions / "Common"),
    ):
        package = ModuleType(name)
        package.__path__ = [str(directory)]
        sys.modules[name] = package

    try:
        import maa.pipeline  # noqa: F401
    except ImportError:
        maa_module = ModuleType("maa")
        pipeline_module = ModuleType("maa.pipeline")
        pipeline_module.JOCR = lambda **kwargs: kwargs
        pipeline_module.JRecognitionType = SimpleNamespace(OCR="OCR")
        sys.modules["maa"] = maa_module
        sys.modules["maa.pipeline"] = pipeline_module

    utils_package = ModuleType("utils")
    utils_package.__path__ = [str(agent_dir / "utils")]
    sys.modules.setdefault("utils", utils_package)
    logger_module = ModuleType("utils.logger")
    logger_module.get_logger = lambda *args, **kwargs: SimpleNamespace(
        debug=lambda *a, **k: None,
        info=lambda *a, **k: None,
        warning=lambda *a, **k: None,
        error=lambda *a, **k: None,
    )
    sys.modules.setdefault("utils.logger", logger_module)

    with patch.object(sys, "path", [str(agent_dir), *sys.path]):
        return import_module("_fish_prompt_actions.Common.fish_prompt")


fish_prompt = load_fish_prompt_module()


class _FakeContext:
    def __init__(self, results):
        self.results = results

    def run_recognition_direct(self, reco_type, param, frame):
        return SimpleNamespace(
            hit=bool(self.results),
            best_result=self.results[0] if self.results else None,
            filtered_results=self.results,
            all_results=self.results,
        )


class FishPromptLabelTest(unittest.TestCase):
    def test_prompt_labels_are_accepted(self):
        for text in ("钓鱼", " 钓鱼 ", "釣魚", "Fishing", "FISHING", "釣り"):
            with self.subTest(text=text):
                self.assertTrue(fish_prompt.is_fish_prompt_label(text))

    def test_npc_dialogue_is_rejected(self):
        # 大世界靠近钓鱼 NPC 时的招呼对话，包含「钓鱼」但不是交互提示。
        for text in ("哟，你也来钓鱼啊！", "需要装备鱼饵才可以钓鱼", "钓鱼准备"):
            with self.subTest(text=text):
                self.assertFalse(fish_prompt.is_fish_prompt_label(text))

    def test_empty_text_is_rejected(self):
        self.assertFalse(fish_prompt.is_fish_prompt_label(None))
        self.assertFalse(fish_prompt.is_fish_prompt_label(""))


class DetectFishPromptTest(unittest.TestCase):
    def test_dialogue_only_is_not_a_prompt(self):
        dialog = SimpleNamespace(text="哟，你也来钓鱼啊！", box=(676, 353, 116, 23))
        box, dialogue_seen = fish_prompt.detect_fish_prompt(
            _FakeContext([dialog]), None
        )
        self.assertIsNone(box)
        self.assertTrue(dialogue_seen)
        self.assertIsNone(fish_prompt.find_fish_prompt(_FakeContext([dialog]), None))

    def test_prompt_label_returns_box(self):
        prompt = SimpleNamespace(text="钓鱼", box=(797, 379, 39, 21))
        box, dialogue_seen = fish_prompt.detect_fish_prompt(
            _FakeContext([prompt]), None
        )
        self.assertEqual(box, (797, 379, 39, 21))
        self.assertFalse(dialogue_seen)

    def test_dialogue_and_prompt_together_prefers_prompt(self):
        dialog = SimpleNamespace(text="哟，你也来钓鱼啊！", box=(676, 353, 116, 23))
        prompt = SimpleNamespace(text="钓鱼", box=(797, 379, 39, 21))
        box, dialogue_seen = fish_prompt.detect_fish_prompt(
            _FakeContext([dialog, prompt]), None
        )
        self.assertEqual(box, (797, 379, 39, 21))
        self.assertTrue(dialogue_seen)


if __name__ == "__main__":
    unittest.main()
