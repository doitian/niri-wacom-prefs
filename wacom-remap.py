#!/usr/bin/env python3
import sys
import evdev
from evdev import UInput, ecodes

SCROLL_STEP = 1

devices = [evdev.InputDevice(p) for p in evdev.list_devices()]
pad = next(d for d in devices if "Intuos Pro M Pad" in d.name)

debug = "--debug" in sys.argv

if debug:
    print(f"Device: {pad.name} ({pad.path})")
    print(f"Capabilities: {pad.capabilities(verbose=True)}")
    print("Listening for events (press Ctrl+C to stop)...\n")
    for event in pad.read_loop():
        if event.type != ecodes.EV_SYN:
            print(
                f"type={event.type} code={event.code} value={event.value}  "
                f"({ecodes.bytype.get(event.type, {}).get(event.code, '?')})"
            )
    sys.exit(0)

ui = UInput(
    events={
        ecodes.EV_KEY: [*range(ecodes.KEY_F13, ecodes.KEY_F20 + 1)],
        ecodes.EV_REL: [ecodes.REL_WHEEL, ecodes.REL_HWHEEL],
    },
    name="wacom-pad-remap",
)

BUTTON_MAP = {
    ecodes.BTN_0: ecodes.KEY_F13,
    ecodes.BTN_1: ecodes.KEY_F14,
    ecodes.BTN_2: ecodes.KEY_F15,
    ecodes.BTN_3: ecodes.KEY_F16,
    ecodes.BTN_4: ecodes.KEY_F17,
    ecodes.BTN_5: ecodes.KEY_F18,
    ecodes.BTN_6: ecodes.KEY_F19,
    ecodes.BTN_7: ecodes.KEY_F20,
}

# Absolute ring tracking (for ABS_WHEEL / ABS_THROTTLE style)
RING_POSITIONS = 72
last_ring_left = None
last_ring_right = None


def ring_diff(current, previous):
    diff = current - previous
    if diff > RING_POSITIONS // 2:
        diff -= RING_POSITIONS
    elif diff < -(RING_POSITIONS // 2):
        diff += RING_POSITIONS
    return diff


pad.grab()

try:
    for event in pad.read_loop():
        if event.type == ecodes.EV_KEY and event.code in BUTTON_MAP:
            ui.write(ecodes.EV_KEY, BUTTON_MAP[event.code], event.value)
            ui.syn()

        # --- Relative dials (REL_WHEEL, REL_DIAL, REL_WHEEL_HI_RES, etc.) ---
        elif event.type == ecodes.EV_REL:
            if event.code in (ecodes.REL_WHEEL, ecodes.REL_WHEEL_HI_RES):
                direction = 1 if event.value > 0 else -1
                ui.write(ecodes.EV_REL, ecodes.REL_WHEEL, direction * SCROLL_STEP)
                ui.syn()
            elif event.code in (
                ecodes.REL_DIAL,
                ecodes.REL_HWHEEL,
                ecodes.REL_HWHEEL_HI_RES,
            ):
                direction = 1 if event.value > 0 else -1
                ui.write(ecodes.EV_REL, ecodes.REL_HWHEEL, direction * SCROLL_STEP)
                ui.syn()

        # --- Absolute rings (ABS_WHEEL / ABS_THROTTLE style) ---
        elif event.type == ecodes.EV_ABS and event.code == ecodes.ABS_WHEEL:
            if event.value == -1:
                last_ring_left = None
                continue
            if last_ring_left is not None:
                diff = ring_diff(event.value, last_ring_left)
                if diff > 0:
                    ui.write(ecodes.EV_REL, ecodes.REL_WHEEL, -SCROLL_STEP)
                    ui.syn()
                elif diff < 0:
                    ui.write(ecodes.EV_REL, ecodes.REL_WHEEL, SCROLL_STEP)
                    ui.syn()
            last_ring_left = event.value

        elif event.type == ecodes.EV_ABS and event.code == ecodes.ABS_THROTTLE:
            if event.value == -1:
                last_ring_right = None
                continue
            if last_ring_right is not None:
                diff = ring_diff(event.value, last_ring_right)
                if diff > 0:
                    ui.write(ecodes.EV_REL, ecodes.REL_HWHEEL, SCROLL_STEP)
                    ui.syn()
                elif diff < 0:
                    ui.write(ecodes.EV_REL, ecodes.REL_HWHEEL, -SCROLL_STEP)
                    ui.syn()
            last_ring_right = event.value
except KeyboardInterrupt:
    pass
finally:
    pad.ungrab()
    ui.close()
