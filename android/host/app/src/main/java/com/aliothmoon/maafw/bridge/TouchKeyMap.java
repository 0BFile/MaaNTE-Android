package com.aliothmoon.maafw.bridge;

import android.view.KeyEvent;

import com.aliothmoon.maafw.remote.internal.PrimaryDisplayManager;
import com.aliothmoon.maafw.remote.internal.VirtualDisplayManager;

/**
 * Translates desktop key actions into Android touch gestures.
 *
 * <p>The Android client has no usable keyboard path: injecting key events does
 * not reach the game, and even if it did the mobile UI is driven by touch.  All
 * {@code ClickKey}/{@code KeyDown}/{@code KeyUp} actions therefore land here and
 * become taps or joystick drags.
 *
 * <p>Coordinates below are in the PI's 1280x720 baseline.  Unlike pipeline
 * Click/Swipe actions, key actions bypass MaaFramework's viewport scaling, so
 * direct injection scales them to the active display's touch resolution
 * (foreground primary display or background virtual display preset).
 *
 * <p>Input classification (do not mix these up):
 * <ul>
 *   <li>Point / absolute target moves (OCR box, Click target, Alt+Click) are
 *       short taps: {@link #tapDown}/{@link #tapUp} at the target point.</li>
 *   <li>Camera / view relative movement has no key equivalent.  It is handled
 *       in Python by {@code Common.utils.look_relative()}, which drags one
 *       finger at (640,360) with contact 7.  A key has no dx/dy, so it must
 *       never be translated into a camera drag here.</li>
 *   <li>W/A/S/D and the D-pad are the floating joystick, not a tap.</li>
 *   <li>KeyDown + KeyUp naturally covers long press: the touch is held between
 *       the two events (minimum 55ms in {@link #tapUp}).</li>
 * </ul>
 */
public final class TouchKeyMap {
    private TouchKeyMap() {
    }

    // 1280x720 virtual display, matching the PI's coordinate baseline.
    private static final int JOY_CENTER_X = 220;
    private static final int JOY_CENTER_Y = 570;
    private static final int JOY_RADIUS = 90;
    private static final int JOY_CONTACT = 0;
    // Floating joystick start point is randomized in a compact bottom-left
    // thumb zone (X 130..310, Y 480..620); each next press jitters ±5px from
    // the previous start, clamped per direction so the 90px direction point
    // stays on screen.
    private static final int JOY_START_MIN_X = 130;
    private static final int JOY_START_MAX_X = 310;
    private static final int JOY_START_MIN_Y = 480;
    private static final int JOY_START_MAX_Y = 620;
    private static final int JOY_START_STEP = 5;

    // Rhythm lanes: measured drum centers on the Android 1280x720 UI
    // (2026-12-29).  Android rhythm play now posts direct random touches from
    // agent Python, so the host key fallback only uses the measured centers.
    private static final int[] LANE_X = {295, 520, 740, 985};
    private static final int LANE_Y = 559;
    private static final int LANE_CONTACT_BASE = 1;

    // Special mode markers sent by the rhythm custom action through
    // post_key_down/up.  They never reach the game.
    private static final int MODE_WORLD = 0;
    private static final int MODE_RHYTHM = 1;
    private static final int MODE_RHYTHM_MARKER = 250;
    private static final int MODE_WORLD_MARKER = 251;
    private static final long RHYTHM_MODE_TIMEOUT_MS = 15 * 60 * 1000L;

    // Fishing mode markers sent by the AutoFish action.  Phase 1 uses F for
    // the hook button; phase 2 holds A/D on the two large left/right buttons.
    private static final int MODE_FISHING_PHASE1 = 2;
    private static final int MODE_FISHING_PHASE2 = 3;
    private static final int FISH_PHASE1_MARKER = 252;
    private static final int FISH_PHASE2_MARKER = 254;
    private static final int FISH_WORLD_MARKER = 253;
    private static final long FISH_MODE_TIMEOUT_MS = 10 * 60 * 1000L;
    private static final int FISH_HOOK_X = 1158;
    private static final int FISH_HOOK_Y = 640;
    private static final int FISH_BAIT_X = 1035;
    private static final int FISH_BAIT_Y = 650;
    private static final int FISH_SHOP_X = 902;
    private static final int FISH_SHOP_Y = 650;
    private static final int FISH_LEFT_X = 177;
    private static final int FISH_LEFT_Y = 583;
    private static final int FISH_RIGHT_X = 1100;
    private static final int FISH_RIGHT_Y = 583;
    private static final int FISH_LEFT_CONTACT = 5;
    private static final int FISH_RIGHT_CONTACT = 6;

    private static final int TAP_CONTACT_BASE = 8;
    private static final int MAX_TAP_CONTACTS = TouchPointerSequence.MAX_CONTACTS - TAP_CONTACT_BASE;
    // Human-like tap rate limit: minimum interval 0.1s and movement speed
    // <= 1500px/s (no 360px two-finger exemption).
    private static final long MIN_TAP_INTERVAL_MS = 100;
    private static final double MAX_TAP_SPEED_PX_PER_MS = 1.5;
    private static long lastTapMs = 0;
    private static int lastTapX = -10000;
    private static int lastTapY = -10000;

    // Key codes are Windows VK values used by the desktop pipelines.
    private static final int VK_LBUTTON = 0x01;
    private static final int VK_RBUTTON = 0x02;
    private static final int VK_SHIFT = 0x10;
    private static final int VK_LSHIFT = 0xA0;
    private static final int VK_RSHIFT = 0xA1;
    private static final int VK_ESCAPE = 0x1B;
    private static final int VK_SPACE = 0x20;
    private static final int VK_RETURN = 0x0D;
    private static final int VK_LEFT = 0x25;
    private static final int VK_UP = 0x26;
    private static final int VK_RIGHT = 0x27;
    private static final int VK_DOWN = 0x28;
    private static final int VK_F = 0x46;
    private static final int VK_E = 0x45;
    private static final int VK_Q = 0x51;
    private static final int VK_M = 0x4D;
    private static final int VK_J = 0x4A;
    private static final int VK_T = 0x54;
    private static final int VK_R = 0x52;
    private static final int VK_G = 0x47;
    private static final int VK_B = 0x42;
    private static final int VK_C = 0x43;
    private static final int VK_A = 0x41;
    private static final int VK_D = 0x44;
    private static final int VK_S = 0x53;
    private static final int VK_W = 0x57;
    private static final int VK_DELETE = 0x2E;
    private static final int VK_4 = 0x34;
    private static final int VK_F1 = 0x70;
    private static final int VK_F2 = 0x71;
    private static final int VK_F3 = 0x72;
    private static final int VK_F4 = 0x73;
    private static final int VK_F5 = 0x74;

    private static final int[] DIR_UP = {0, -1};
    private static final int[] DIR_DOWN = {0, 1};
    private static final int[] DIR_LEFT = {-1, 0};
    private static final int[] DIR_RIGHT = {1, 0};

    private static final int BASE_WIDTH = 1280;
    private static final int BASE_HEIGHT = 720;

    /** Touch resolution of the display being driven, in the same space as the controller. */
    private static int[] touchResolution(int displayId) {
        if (displayId == PrimaryDisplayManager.DISPLAY_ID) {
            kotlin.Pair<Integer, Integer> size = PrimaryDisplayManager.INSTANCE.getCaptureSize();
            if (size != null) {
                Integer w = size.getFirst();
                Integer h = size.getSecond();
                if (w != null && h != null && w > 0 && h > 0) {
                    return new int[]{w, h};
                }
            }
        } else {
            VirtualDisplayManager.DisplayConfig cfg = VirtualDisplayManager.INSTANCE.getConfig();
            if (cfg != null && cfg.getWidth() > 0 && cfg.getHeight() > 0) {
                return new int[]{cfg.getWidth(), cfg.getHeight()};
            }
        }
        return new int[]{BASE_WIDTH, BASE_HEIGHT};
    }

    private static int scaleCoord(int value, int base, int actual) {
        return Math.round(value * actual / (float) base);
    }

    private static InputControlUtils.TouchResult inputDown(int x, int y, int contact, int displayId) {
        int[] size = touchResolution(displayId);
        return InputControlUtils.down(
                scaleCoord(x, BASE_WIDTH, size[0]),
                scaleCoord(y, BASE_HEIGHT, size[1]),
                contact,
                displayId);
    }

    private static boolean inputMove(int x, int y, int contact, int displayId) {
        int[] size = touchResolution(displayId);
        return InputControlUtils.move(
                scaleCoord(x, BASE_WIDTH, size[0]),
                scaleCoord(y, BASE_HEIGHT, size[1]),
                contact,
                displayId);
    }

    private static boolean inputUp(int x, int y, int contact, int displayId) {
        int[] size = touchResolution(displayId);
        return InputControlUtils.up(
                scaleCoord(x, BASE_WIDTH, size[0]),
                scaleCoord(y, BASE_HEIGHT, size[1]),
                contact,
                displayId);
    }

    private static boolean joystickActive;
    private static int joystickDisplayId;
    private static boolean upPressed;
    private static boolean downPressed;
    private static boolean leftPressed;
    private static boolean rightPressed;
    private static int lastJoyX = JOY_CENTER_X;
    private static int lastJoyY = JOY_CENTER_Y;
    private static int joyStartX = JOY_CENTER_X;
    private static int joyStartY = JOY_CENTER_Y;
    private static int lastJoyStartX = -1;
    private static int lastJoyStartY = -1;

    private static boolean[] laneDown = new boolean[4];
    private static int laneDisplayId;

    private static int mode = MODE_WORLD;
    private static long rhythmModeUntil;
    private static boolean fishLeftDown;
    private static boolean fishRightDown;
    private static int fishDisplayId;
    private static long fishingModeUntil;

    /**
     * After StartApp, the pipeline's SceneAnyEnterWorld sees a black/logo
     * screen before any OCR node can match and fires the Esc fallback.  Keep
     * that fallback quiet for the initial launch window.
     */
    private static volatile long fallbackSuppressUntil;

    public static void suppressFallbackFor(long millis) {
        long until = System.currentTimeMillis() + millis;
        if (until > fallbackSuppressUntil) {
            fallbackSuppressUntil = until;
        }
    }

    /** Per-key tap state so simultaneous keyDown/keyUp pairs do not collide. */
    private static final class TapState {
        int contact;
        int x;
        int y;
        long downAt;
    }

    private static final TapState[] TAP_STATES = new TapState[256];

    static {
        for (int i = 0; i < TAP_STATES.length; i++) {
            TAP_STATES[i] = new TapState();
        }
    }

    public static synchronized boolean onKeyDown(int keyCode, int displayId) {
        if (keyCode == MODE_RHYTHM_MARKER) {
            mode = MODE_RHYTHM;
            rhythmModeUntil = System.currentTimeMillis() + RHYTHM_MODE_TIMEOUT_MS;
            return true;
        }
        if (keyCode == MODE_WORLD_MARKER) {
            mode = MODE_WORLD;
            rhythmModeUntil = 0;
            releaseAllRhythmLanes(displayId);
            return true;
        }
        if (keyCode == FISH_PHASE1_MARKER) {
            mode = MODE_FISHING_PHASE1;
            fishingModeUntil = System.currentTimeMillis() + FISH_MODE_TIMEOUT_MS;
            releaseFishContacts(displayId);
            return true;
        }
        if (keyCode == FISH_PHASE2_MARKER) {
            mode = MODE_FISHING_PHASE2;
            fishingModeUntil = System.currentTimeMillis() + FISH_MODE_TIMEOUT_MS;
            releaseFishContacts(displayId);
            return true;
        }
        if (keyCode == FISH_WORLD_MARKER) {
            mode = MODE_WORLD;
            fishingModeUntil = 0;
            releaseFishContacts(displayId);
            return true;
        }
        if (mode == MODE_RHYTHM && System.currentTimeMillis() > rhythmModeUntil) {
            releaseAllRhythmLanes(0);
            mode = MODE_WORLD;
        }
        if ((mode == MODE_FISHING_PHASE1 || mode == MODE_FISHING_PHASE2)
                && System.currentTimeMillis() > fishingModeUntil) {
            releaseFishContacts(displayId);
            mode = MODE_WORLD;
        }

        if (mode == MODE_FISHING_PHASE1) {
            int[] fishPoint = fishPhase1Point(keyCode);
            if (fishPoint != null) {
                return tapDown(keyCode, fishPoint[0], fishPoint[1], displayId);
            }
            return true;
        }
        if (mode == MODE_FISHING_PHASE2) {
            if (keyCode == VK_A) {
                if (!fishLeftDown) {
                    fishLeftDown = true;
                    fishDisplayId = displayId;
                    inputDown(FISH_LEFT_X, FISH_LEFT_Y,
                            FISH_LEFT_CONTACT, displayId);
                }
                return true;
            }
            if (keyCode == VK_D) {
                if (!fishRightDown) {
                    fishRightDown = true;
                    fishDisplayId = displayId;
                    inputDown(FISH_RIGHT_X, FISH_RIGHT_Y,
                            FISH_RIGHT_CONTACT, displayId);
                }
                return true;
            }
            if (keyCode == VK_ESCAPE) {
                return tapDown(keyCode, 1219, 44, displayId);
            }
            return true;
        }

        if (isModifier(keyCode) || keyCode == VK_DELETE) {
            return true;
        }

        if (mode == MODE_RHYTHM) {
            int lane = rhythmLane(keyCode);
            if (lane >= 0) {
                if (!laneDown[lane]) {
                    if (!acquireTapSlot(LANE_X[lane], LANE_Y, false)) {
                        return true;
                    }
                    laneDown[lane] = true;
                    laneDisplayId = displayId;
                    inputDown(LANE_X[lane], LANE_Y, LANE_CONTACT_BASE + lane, displayId);
                }
                return true;
            }
        }

        int[] dir = direction(keyCode);
        if (dir != null) {
            setJoystickDirection(keyCode, true);
            updateJoystick(displayId);
            return true;
        }

        int[] point = tapPoint(keyCode);
        if (point == null) {
            // Not a key the mobile UI exposes; consume it rather than sending
            // a keyboard event the game would ignore.
            return true;
        }
        return tapDown(keyCode, point[0], point[1], displayId);
    }

    public static synchronized boolean onKeyUp(int keyCode, int displayId) {
        if (keyCode == MODE_RHYTHM_MARKER || keyCode == MODE_WORLD_MARKER) {
            return true;
        }
        if (keyCode == FISH_PHASE1_MARKER || keyCode == FISH_PHASE2_MARKER) {
            return true;
        }
        if (keyCode == FISH_WORLD_MARKER) {
            releaseFishContacts(displayId);
            return true;
        }
        if (mode == MODE_FISHING_PHASE1) {
            int[] fishPoint = fishPhase1Point(keyCode);
            if (fishPoint != null) {
                return tapUp(keyCode, fishPoint[0], fishPoint[1], displayId);
            }
            return true;
        }
        if (mode == MODE_FISHING_PHASE2) {
            if (keyCode == VK_A) {
                if (fishLeftDown) {
                    fishLeftDown = false;
                    inputUp(FISH_LEFT_X, FISH_LEFT_Y,
                            FISH_LEFT_CONTACT, fishDisplayId);
                }
                return true;
            }
            if (keyCode == VK_D) {
                if (fishRightDown) {
                    fishRightDown = false;
                    inputUp(FISH_RIGHT_X, FISH_RIGHT_Y,
                            FISH_RIGHT_CONTACT, fishDisplayId);
                }
                return true;
            }
            if (keyCode == VK_ESCAPE) {
                return tapUp(keyCode, 1219, 44, displayId);
            }
            return true;
        }
        if (mode == MODE_RHYTHM) {
            int lane = rhythmLane(keyCode);
            if (lane >= 0) {
                if (laneDown[lane]) {
                    laneDown[lane] = false;
                    inputUp(LANE_X[lane], LANE_Y,
                            LANE_CONTACT_BASE + lane, laneDisplayId);
                }
                return true;
            }
        }

        int[] dir = direction(keyCode);
        if (dir != null) {
            setJoystickDirection(keyCode, false);
            updateJoystick(displayId);
            return true;
        }

        int[] point = tapPoint(keyCode);
        if (point == null) {
            return true;
        }
        return tapUp(keyCode, point[0], point[1], displayId);
    }

    private static boolean acquireTapSlot(int x, int y, boolean wait) {
        long nowMs = android.os.SystemClock.uptimeMillis();
        long requiredMs = MIN_TAP_INTERVAL_MS;
        if (lastTapMs != 0) {
            double dist = Math.hypot(x - lastTapX, y - lastTapY);
            requiredMs = Math.max(
                    MIN_TAP_INTERVAL_MS,
                    (long) Math.ceil(dist / MAX_TAP_SPEED_PX_PER_MS));
        }
        long elapsed = nowMs - lastTapMs;
        if (elapsed < requiredMs) {
            if (!wait) {
                return false;
            }
            try {
                Thread.sleep(requiredMs - elapsed);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            nowMs = android.os.SystemClock.uptimeMillis();
        }
        lastTapMs = nowMs;
        lastTapX = x;
        lastTapY = y;
        return true;
    }

    private static boolean tapDown(int keyCode, int x, int y, int displayId) {
        if (keyCode < 0 || keyCode >= TAP_STATES.length) {
            return true;
        }
        acquireTapSlot(x, y, true);
        TapState state = TAP_STATES[keyCode];
        state.x = x;
        state.y = y;
        state.downAt = System.currentTimeMillis();
        state.contact = TAP_CONTACT_BASE + (keyCode % MAX_TAP_CONTACTS);
        return inputDown(x, y, state.contact, displayId)
                == InputControlUtils.TouchResult.DELIVERED;
    }

    private static boolean tapUp(int keyCode, int x, int y, int displayId) {
        if (keyCode < 0 || keyCode >= TAP_STATES.length) {
            return true;
        }
        TapState state = TAP_STATES[keyCode];
        // A down/up pair from ClickKey is often only a few milliseconds apart;
        // the game's mobile UI needs a short press to register.
        long held = System.currentTimeMillis() - state.downAt;
        if (held < 55) {
            try {
                Thread.sleep(55 - held);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }
        return inputUp(x, y, state.contact, displayId);
    }

    private static void setJoystickDirection(int keyCode, boolean pressed) {
        switch (keyCode) {
            case VK_W:
            case VK_UP:
            case KeyEvent.KEYCODE_DPAD_UP:
                upPressed = pressed;
                break;
            case VK_S:
            case VK_DOWN:
            case KeyEvent.KEYCODE_DPAD_DOWN:
                downPressed = pressed;
                break;
            case VK_A:
            case VK_LEFT:
            case KeyEvent.KEYCODE_DPAD_LEFT:
                leftPressed = pressed;
                break;
            case VK_D:
            case VK_RIGHT:
            case KeyEvent.KEYCODE_DPAD_RIGHT:
                rightPressed = pressed;
                break;
            default:
                break;
        }
    }

    private static void updateJoystick(int displayId) {
        boolean any = upPressed || downPressed || leftPressed || rightPressed;
        if (!any) {
            if (joystickActive) {
                inputUp(lastJoyX, lastJoyY, JOY_CONTACT, joystickDisplayId);
                joystickActive = false;
            }
            return;
        }

        int dx = (rightPressed ? 1 : 0) - (leftPressed ? 1 : 0);
        int dy = (downPressed ? 1 : 0) - (upPressed ? 1 : 0);

        if (!joystickActive) {
            // The mobile game uses a floating joystick: it appears where the
            // finger goes down. Pick a random start in the bottom-left region,
            // keeping enough room for the 90px direction point on screen.
            int minX = JOY_START_MIN_X;
            int maxX = JOY_START_MAX_X;
            int minY = JOY_START_MIN_Y;
            int maxY = JOY_START_MAX_Y;
            if (dx < 0) {
                minX = Math.max(minX, JOY_RADIUS);
            }
            if (dx > 0) {
                maxX = Math.min(maxX, 1279 - JOY_RADIUS);
            }
            if (dy < 0) {
                minY = Math.max(minY, JOY_RADIUS);
            }
            if (dy > 0) {
                maxY = Math.min(maxY, 719 - JOY_RADIUS);
            }
            java.util.concurrent.ThreadLocalRandom random =
                    java.util.concurrent.ThreadLocalRandom.current();
            if (lastJoyStartX < 0) {
                // 首次在区域内随机；之后每次相对上次起点随机 ±5px（按当前方向约束裁剪）
                joyStartX = minX + random.nextInt(maxX - minX + 1);
                joyStartY = minY + random.nextInt(maxY - minY + 1);
            } else {
                joyStartX = Math.max(minX, Math.min(maxX,
                        lastJoyStartX + random.nextInt(JOY_START_STEP * 2 + 1) - JOY_START_STEP));
                joyStartY = Math.max(minY, Math.min(maxY,
                        lastJoyStartY + random.nextInt(JOY_START_STEP * 2 + 1) - JOY_START_STEP));
            }
            lastJoyStartX = joyStartX;
            lastJoyStartY = joyStartY;
            joystickDisplayId = displayId;
            inputDown(joyStartX, joyStartY, JOY_CONTACT, displayId);
            joystickActive = true;
        }
        double length = Math.hypot(dx, dy);
        int x = joyStartX + (int) Math.round(dx / length * JOY_RADIUS);
        int y = joyStartY + (int) Math.round(dy / length * JOY_RADIUS);
        x = Math.max(0, Math.min(1279, x));
        y = Math.max(0, Math.min(719, y));
        inputMove(x, y, JOY_CONTACT, joystickDisplayId);
        lastJoyX = x;
        lastJoyY = y;
    }

    private static void releaseAllRhythmLanes(int displayId) {
        for (int i = 0; i < laneDown.length; i++) {
            if (laneDown[i]) {
                laneDown[i] = false;
                inputUp(LANE_X[i], LANE_Y, LANE_CONTACT_BASE + i,
                        laneDisplayId != 0 ? laneDisplayId : displayId);
            }
        }
    }

    private static boolean isModifier(int keyCode) {
        // Shift is the mobile dodge button, not a modifier.
        return keyCode == 0x11 || keyCode == 0x12
                || keyCode == 0xA2 || keyCode == 0xA3
                || keyCode == 0xA4 || keyCode == 0xA5;
    }

    private static int rhythmLane(int keyCode) {
        switch (keyCode) {
            case VK_D:
                return 0;
            case VK_F:
                return 1;
            case 0x4A: // J
                return 2;
            case 0x4B: // K
                return 3;
            default:
                return -1;
        }
    }

    private static int[] direction(int keyCode) {
        switch (keyCode) {
            case VK_W:
            case VK_UP:
            case KeyEvent.KEYCODE_DPAD_UP:
                return DIR_UP;
            case VK_S:
            case VK_DOWN:
            case KeyEvent.KEYCODE_DPAD_DOWN:
                return DIR_DOWN;
            case VK_A:
            case VK_LEFT:
            case KeyEvent.KEYCODE_DPAD_LEFT:
                return DIR_LEFT;
            case VK_D:
            case VK_RIGHT:
            case KeyEvent.KEYCODE_DPAD_RIGHT:
                return DIR_RIGHT;
            default:
                return null;
        }
    }

    private static int[] fishPhase1Point(int keyCode) {
        switch (keyCode) {
            case VK_F:      // hook / start fishing button
                return new int[]{FISH_HOOK_X, FISH_HOOK_Y};
            case VK_E:      // change bait
                return new int[]{FISH_BAIT_X, FISH_BAIT_Y};
            case VK_R:      // tackle shop
                return new int[]{FISH_SHOP_X, FISH_SHOP_Y};
            case VK_ESCAPE: // default close
                return new int[]{1219, 44};
            default:
                return null;
        }
    }

    private static void releaseFishContacts(int displayId) {
        int d = displayId != 0 ? displayId : fishDisplayId;
        if (fishLeftDown) {
            inputUp(FISH_LEFT_X, FISH_LEFT_Y, FISH_LEFT_CONTACT, d);
            fishLeftDown = false;
        }
        if (fishRightDown) {
            inputUp(FISH_RIGHT_X, FISH_RIGHT_Y, FISH_RIGHT_CONTACT, d);
            fishRightDown = false;
        }
    }

    private static int[] tapPoint(int keyCode) {
        switch (keyCode) {
            case VK_ESCAPE: // last-resort close/exit fallback only
                // Swallow the fallback during the initial StartApp window:
                // the black/logo screen matches no OCR node yet.
                if (System.currentTimeMillis() < fallbackSuppressUntil) {
                    return null;
                }
                return new int[]{1219, 44};
            case VK_4:      // mobile only shows 1/2/3; consume 4 instead of
                            // falling through to a desktop keyboard event.
            default:
                // World HUD keys are handled by MaaFW Click nodes (OCR/template/
                // safe target rects) instead of host key->point mapping.
                return null;
        }
    }
}