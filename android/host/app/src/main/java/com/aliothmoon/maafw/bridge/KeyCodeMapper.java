package com.aliothmoon.maafw.bridge;

import android.view.KeyEvent;

/**
 * MaaNTE (and most desktop MaaFramework projects) author pipeline key codes as
 * Windows virtual-key values. Android's {@link KeyEvent} uses a completely
 * different table, so a pipeline that says {@code 70} (VK_F) would otherwise
 * inject an unrelated media key.
 *
 * <p>The mapper only touches values that are unambiguously Windows VK codes;
 * callers that already pass an Android key code keep working unchanged.
 */
public final class KeyCodeMapper {
    private KeyCodeMapper() {
    }

    public static int toAndroid(int keyCode) {
        // Letters: VK_A..VK_Z (65..90) -> KEYCODE_A..KEYCODE_Z (29..54)
        if (keyCode >= 0x41 && keyCode <= 0x5A) {
            return KeyEvent.KEYCODE_A + (keyCode - 0x41);
        }
        // Digits: VK_0..VK_9 (48..57) -> KEYCODE_0..KEYCODE_9 (7..16)
        if (keyCode >= 0x30 && keyCode <= 0x39) {
            return KeyEvent.KEYCODE_0 + (keyCode - 0x30);
        }
        // Function keys: VK_F1..VK_F12 (112..123) -> KEYCODE_F1..KEYCODE_F12 (131..142)
        if (keyCode >= 0x70 && keyCode <= 0x7B) {
            return KeyEvent.KEYCODE_F1 + (keyCode - 0x70);
        }
        switch (keyCode) {
            case 0x08: return KeyEvent.KEYCODE_DEL;        // VK_BACK
            case 0x09: return KeyEvent.KEYCODE_TAB;        // VK_TAB
            case 0x0D: return KeyEvent.KEYCODE_ENTER;      // VK_RETURN
            case 0x10: return KeyEvent.KEYCODE_SHIFT_LEFT; // VK_SHIFT
            case 0x11: return KeyEvent.KEYCODE_CTRL_LEFT;  // VK_CONTROL
            case 0x12: return KeyEvent.KEYCODE_ALT_LEFT;   // VK_MENU
            case 0x13: return KeyEvent.KEYCODE_BREAK;      // VK_PAUSE
            case 0x14: return KeyEvent.KEYCODE_CAPS_LOCK;  // VK_CAPITAL
            case 0x1B: return KeyEvent.KEYCODE_ESCAPE;     // VK_ESCAPE
            case 0x20: return KeyEvent.KEYCODE_SPACE;      // VK_SPACE
            case 0x21: return KeyEvent.KEYCODE_MOVE_HOME;  // VK_PRIOR (page up family)
            case 0x22: return KeyEvent.KEYCODE_PAGE_DOWN;  // VK_NEXT
            case 0x23: return KeyEvent.KEYCODE_MOVE_END;   // VK_END
            case 0x24: return KeyEvent.KEYCODE_MOVE_HOME;  // VK_HOME
            case 0x25: return KeyEvent.KEYCODE_DPAD_LEFT;  // VK_LEFT
            case 0x26: return KeyEvent.KEYCODE_DPAD_UP;    // VK_UP
            case 0x27: return KeyEvent.KEYCODE_DPAD_RIGHT; // VK_RIGHT
            case 0x28: return KeyEvent.KEYCODE_DPAD_DOWN;  // VK_DOWN
            case 0x2D: return KeyEvent.KEYCODE_INSERT;     // VK_INSERT
            case 0x2E: return KeyEvent.KEYCODE_FORWARD_DEL;// VK_DELETE
            case 0x5B: return KeyEvent.KEYCODE_META_LEFT;  // VK_LWIN
            case 0x5C: return KeyEvent.KEYCODE_META_RIGHT; // VK_RWIN
            case 0xA0: return KeyEvent.KEYCODE_SHIFT_LEFT; // VK_LSHIFT
            case 0xA1: return KeyEvent.KEYCODE_SHIFT_RIGHT;// VK_RSHIFT
            case 0xA2: return KeyEvent.KEYCODE_CTRL_LEFT;  // VK_LCONTROL
            case 0xA3: return KeyEvent.KEYCODE_CTRL_RIGHT; // VK_RCONTROL
            case 0xA4: return KeyEvent.KEYCODE_ALT_LEFT;   // VK_LMENU
            case 0xA5: return KeyEvent.KEYCODE_ALT_RIGHT;  // VK_RMENU
            case 0xBA: return KeyEvent.KEYCODE_SEMICOLON;  // VK_OEM_1 ';'
            case 0xBB: return KeyEvent.KEYCODE_EQUALS;     // VK_OEM_PLUS '='
            case 0xBC: return KeyEvent.KEYCODE_COMMA;      // VK_OEM_COMMA ','
            case 0xBD: return KeyEvent.KEYCODE_MINUS;      // VK_OEM_MINUS '-'
            case 0xBE: return KeyEvent.KEYCODE_PERIOD;     // VK_OEM_PERIOD '.'
            case 0xBF: return KeyEvent.KEYCODE_SLASH;      // VK_OEM_2 '/'
            case 0xC0: return KeyEvent.KEYCODE_GRAVE;      // VK_OEM_3 '`'
            case 0xDB: return KeyEvent.KEYCODE_LEFT_BRACKET;  // VK_OEM_4 '['
            case 0xDC: return KeyEvent.KEYCODE_BACKSLASH;     // VK_OEM_5 '\'
            case 0xDD: return KeyEvent.KEYCODE_RIGHT_BRACKET; // VK_OEM_6 ']'
            case 0xDE: return KeyEvent.KEYCODE_APOSTROPHE;    // VK_OEM_7 '\''
            default: return keyCode;
        }
    }
}