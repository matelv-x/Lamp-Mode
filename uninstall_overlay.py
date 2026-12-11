#!/usr/bin/env python3
from pathlib import Path
import re
import sys

from dhd_overlay import (
    GATE_LAMP_UPDATE, GATE_UPDATE, KAWOOSH_FRAME_LOOPS, KAWOOSH_SIGNATURE,
    LAMP_KAWOOSH_CANCEL, LAMP_KAWOOSH_CONTEXT, LEGACY_KAWOOSH_CANCEL,
    LEGACY_KAWOOSH_SIGNATURE, unpatch_keyboard,
)


def replace_all(text, old, new):
    return text.replace(old, new)


def remove_pattern(text, pattern):
    return re.sub(pattern, "", text, count=1, flags=re.DOTALL)


def remote_close_signature(text):
    pattern = re.compile(
        r"(?ms)^    def notify_remote_wormhole_close\(.*?"
        r"(?=^    (?:@|def )|^class |\Z)"
    )
    match = pattern.search(text)
    return (
        text.count("self.outgoing_remote_ip"),
        text.count("self.remote_disconnect_sent"),
        match.group(0) if match else None,
    )


def plan_update(path, transform, forbidden):
    text = path.read_text()
    protected = (
        remote_close_signature(text)
        if path.name == "stargate.py"
        else None
    )
    updated = transform(text)
    if protected is not None and remote_close_signature(updated) != protected:
        raise RuntimeError(
            f"Refusing to alter authoritative remote-close integration in {path}"
        )
    leftovers = [marker for marker in forbidden if marker in updated]
    if leftovers:
        raise RuntimeError(f"Lamp Mode markers remain in {path}: {leftovers}")
    if path.suffix == ".py":
        compile(updated, str(path), "exec")
    return path, text, updated


def unpatch_stargate(text):
    text = text.replace(GATE_LAMP_UPDATE, GATE_UPDATE, 1)
    text = remove_pattern(
        text,
        r"\n        # Lamp mode state:[^\n]*\n"
        r"        self\.lamp_mode = False\n"
        r"        self\.lamp_color = \(255, 255, 255\)\n"
        r"        self\.lamp_brightness = 255\n"
        r"        self\.lamp_animation = \"static\"\n"
        r"        self\.lamp_animation_active = False\n"
        r"        self\._lamp_animation_thread = None\n",
    )
    text = remove_pattern(
        text,
        r"\n\n    LAMP_ANIMATIONS = \[.*?"
        r"        self\.log\.log\(f\"Lamp animation thread stopped: \{animation\}\"\)\n",
    )
    return text


def unpatch_animation(text):
    text = text.replace(LEGACY_KAWOOSH_SIGNATURE, KAWOOSH_SIGNATURE, 1)
    text = text.replace(LAMP_KAWOOSH_CONTEXT, "", 1)
    for loop in KAWOOSH_FRAME_LOOPS:
        text = text.replace(loop + LAMP_KAWOOSH_CANCEL, loop, 1)
        text = text.replace(loop + LEGACY_KAWOOSH_CANCEL, loop, 1)
    text = replace_all(
        text,
        'if not self.stargate.wormhole_active and not getattr(self.stargate, "lamp_animation_active", False):  # if the animation is cancelled',
        "if not self.stargate.wormhole_active:  # if the wormhole is cancelled",
    )
    text = replace_all(
        text,
        'while current_pattern != new_pattern and (self.stargate.wormhole_active or getattr(self.stargate, "lamp_animation_active", False)):',
        "while current_pattern != new_pattern and self.stargate.wormhole_active:",
    )
    text = re.sub(
        r'if not self\.stargate\.wormhole_active and not self\.stargate\.lamp_animation_active:'
        r'  # if the wormhole/lamp animation is cancelled',
        'if not self.stargate.wormhole_active:  # if the wormhole is cancelled',
        text,
    )
    text = replace_all(
        text,
        'while current_pattern != new_pattern and (self.stargate.wormhole_active or self.stargate.lamp_animation_active):',
        "while current_pattern != new_pattern and self.stargate.wormhole_active:",
    )
    text = replace_all(
        text,
        '                if not self.stargate.wormhole_active and not getattr(self.stargate, "lamp_animation_active", False):\n'
        "                    return\n",
        "",
    )
    return text


def unpatch_server(text):
    status_pattern = (
        r"                    \"speed_dial_full_address\":\s+self\.stargate\.cfg\.get\('dialing_address_book_dials_full_address'\),\n"
        r"                    \"lamp_mode\":\s+self\.stargate\.lamp_mode,\n"
        r"                    \"lamp_color\":\s+list\(self\.stargate\.lamp_color\),\n"
        r"                    \"lamp_brightness\":\s+self\.stargate\.lamp_brightness,\n"
        r"                    \"lamp_animation\":\s+self\.stargate\.lamp_animation\n"
    )
    text = re.sub(
        status_pattern,
        '                    "speed_dial_full_address":  self.stargate.cfg.get(\'dialing_address_book_dials_full_address\')\n',
        text,
        count=1,
    )
    text = remove_pattern(
        text,
        r"            elif request_path == '/get/lamp_status':\n.*?"
        r"            elif request_path == '/get/lamp_animations':\n"
        r"                data = \{\"animations\": self\.stargate\.LAMP_ANIMATIONS\}\n\n",
    )
    text = remove_pattern(
        text,
        r"            elif self\.path == '/do/lamp_on':\n.*?"
        r"(?=            elif self\.path == \"/do/dhd_test_enable\":\n)",
    )
    text = re.sub(
        r'(            elif self\.path == "/do/(?:dynamic_wormhole_on|blackhole_on|wormhole_on|wormhole_off|simulate_incoming|dhd_press|clear_outgoing_buffer)":\n)'
        r'                if self\.stargate\.lamp_mode:\n'
        r'                    self\.stargate\.set_lamp_mode\(False\)\n',
        r"\1",
        text,
    )
    return text


def unpatch_html(text):
    return remove_pattern(
        text,
        r"        <hr />\n(?:[ \t]*\n)*        <h4>LED Strip &mdash; Lamp Mode</h4>.*?"
        r"        <div id=\"lamp_animation_buttons\"[^\n]*></div>\n(?:[ \t]*\n)*",
    )


def unpatch_js(text):
    text = text.replace("  updateLampStatus(data);\n", "")
    return remove_pattern(
        text,
        r"\n\n// Lamp Mode controls[^\n]*\n.*?"
        r"\$\((?:initLampControls|function\(\) \{ initLampControls\(\); \})\);\n",
    )


def main(target):
    html_markers = ("lamp_status_bar", "Lamp Mode</h4>")
    targets = [
        ("classes/StargateMilkyWay/stargate.py", unpatch_stargate,
         ("Lamp mode state:", "LAMP_ANIMATIONS", "def set_lamp_mode", GATE_LAMP_UPDATE)),
        ("classes/keyboard_manager.py", unpatch_keyboard,
         ("handle_dhd_lamp_center", "LAMP_GESTURE_MAX_GAP", "_lamp_press_count",
          "_lamp_last_press", "lamp_monotonic", "keyboard.on_release_key(\"a\", release_center)")),
        ("classes/StargateMilkyWay/wormhole_animation_manager.py", unpatch_animation,
         ("lamp_animation_active", LEGACY_KAWOOSH_SIGNATURE, "_lamp_animation_thread")),
        ("classes/web_server.py", unpatch_server,
         ("/get/lamp_status", "/do/lamp_on", "self.stargate.lamp_mode")),
        ("web/debug.htm", unpatch_html, html_markers),
        ("web/js/debug.js", unpatch_js, ("Lamp Mode controls", "updateLampStatus")),
    ]

    # Include the cached pages so a later Archive update cannot restore the controls.
    for snapshot in ("managed", "originals"):
        path = f"web/.stellar-archive-addon/{snapshot}/original-nav-pages/debug.htm"
        if (target / path).is_file():
            targets.append((path, unpatch_html, html_markers))

    updates = [plan_update(target / name, transform, forbidden)
               for name, transform, forbidden in targets]
    for path, original, updated in updates:
        if updated != original:
            path.write_text(updated)
            print(f"Updated: {path}")
        else:
            print(f"Already clean: {path}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "/home/pi/sg1_v4"))
