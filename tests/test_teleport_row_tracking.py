import sys
import unittest
from importlib import import_module
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch


def load_teleport_module():
    # 只加载地图传送模块，避免导入整个 custom.action 注册原生动作。
    agent_dir = Path(__file__).resolve().parents[1] / "agent"
    actions = agent_dir / "custom" / "action"
    for name, directory in (
        ("_teleport_actions", actions),
        ("_teleport_actions.Common", actions / "Common"),
        ("_teleport_actions.MapTeleport", actions / "MapTeleport"),
    ):
        package = ModuleType(name)
        package.__path__ = [str(directory)]
        sys.modules[name] = package
    with patch.object(sys, "path", [str(agent_dir), *sys.path]):
        return import_module("_teleport_actions.MapTeleport.teleport_to_point")


teleport = load_teleport_module()
Row = teleport._AndroidListRow


class RowTrackingTest(unittest.TestCase):
    def test_first_screen_rows_keep_list_order(self):
        rows, next_id = teleport._update_tracked_rows(
            [], [(230.0, 23.0), (350.0, 23.0)], next_row_id=0
        )
        self.assertEqual([row.row_id for row in rows], [0, 1])
        self.assertEqual(next_id, 2)
        self.assertEqual(rows[0].center_y, 230.0)
        self.assertEqual(rows[1].center_y, 350.0)

    def test_scrolled_old_row_is_reused_instead_of_counted_twice(self):
        first, next_id = teleport._update_tracked_rows(
            [], [(230.0, 23.0)], next_row_id=0
        )
        # 列表上移 60px：旧行从 230 移到 170，新行出现在 350。
        for shift in (60.0, None):
            with self.subTest(shift=shift):
                rows, updated_next_id = teleport._update_tracked_rows(
                    first,
                    [(170.0, 23.0), (350.0, 23.0)],
                    next_row_id=next_id,
                    shift=shift,
                )
                self.assertEqual([row.row_id for row in rows], [0, 1])
                self.assertEqual(updated_next_id, 2)
                self.assertEqual(rows[1].center_y, 350.0)

    def test_scroll_past_old_row_assigns_new_row_id(self):
        first, next_id = teleport._update_tracked_rows(
            [], [(220.0, 23.0)], next_row_id=0
        )
        # 旧行完全滚出顶部，新行进入 340，不应再点回旧 id。
        second, next_id = teleport._update_tracked_rows(
            first, [(340.0, 23.0)], next_row_id=next_id, shift=160.0
        )
        self.assertEqual([row.row_id for row in second], [1])
        self.assertEqual(next_id, 2)

    def test_scroll_reveals_second_and_third_rows(self):
        frame1, next_id = teleport._update_tracked_rows(
            [], [(220.0, 23.0)], next_row_id=0
        )
        frame2, next_id = teleport._update_tracked_rows(
            frame1,
            [(180.0, 23.0), (340.0, 23.0)],
            next_row_id=next_id,
            shift=40.0,
        )
        frame3, next_id = teleport._update_tracked_rows(
            frame2,
            [(180.0, 23.0), (340.0, 23.0), (500.0, 23.0)],
            next_row_id=next_id,
            shift=0.0,
        )
        self.assertEqual(next_id, 3)
        self.assertEqual(
            {row.row_id: row.center_y for row in frame2},
            {0: 180.0, 1: 340.0},
        )
        self.assertEqual(
            {row.row_id: row.center_y for row in frame3},
            {0: 180.0, 1: 340.0, 2: 500.0},
        )


class AndroidIconSelectionTest(unittest.TestCase):
    def setUp(self):
        self.context = Mock()
        self.context.tasker.stopping = False

    def run_click(self, frames, matches_by_frame, target_index):
        serial_frames = iter(frames)
        serial_matches = iter(matches_by_frame)
        with patch.object(teleport, "_wait_screen_still", side_effect=lambda *a, **k: next(serial_frames)), \
                patch.object(teleport, "_find_template_matches", side_effect=lambda *a, **k: next(serial_matches)), \
                patch.object(teleport, "_estimate_frame_scroll", return_value=None), \
                patch.object(teleport, "_android_tap") as tap, \
                patch.object(teleport.time, "sleep"):
            result = teleport._click_android_teleport_icon(
                self.context, object(), target_index
            )
        return result, tap

    def test_second_icon_after_scroll_clicks_new_row(self):
        frames = [object(), object()]
        matches = [
            [(900, 218, 18, 23, 0.9)],
            [(900, 168, 18, 23, 0.9), (900, 348, 18, 23, 0.9)],
        ]
        result, tap = self.run_click(frames, matches, 2)
        self.assertTrue(result)
        tap.assert_called_once_with(self.context, 1000, 359.5)
        self.context.tasker.controller.post_swipe.assert_called_once()

    def test_missing_icon_scrolls_to_bottom_and_fails(self):
        frames = [object() for _ in range(4)]
        same_matches = [[(900, 218, 18, 23, 0.9)] for _ in range(4)]
        result, tap = self.run_click(frames, same_matches, 3)
        self.assertFalse(result)
        tap.assert_not_called()
        self.assertEqual(
            self.context.tasker.controller.post_swipe.call_count, 3
        )


if __name__ == "__main__":
    unittest.main()
