"""Reversible edits for the physical DHD Lamp Mode shortcut."""

GATE_UPDATE = "        while self.running: # If we have not aborted\n"
GATE_LAMP_UPDATE = GATE_UPDATE + """            if self.lamp_mode and self.has_dialing_activity():
                self.set_lamp_mode(False)

"""

KAWOOSH_SIGNATURE = "    def animate_kawoosh(self):\n"
LEGACY_KAWOOSH_SIGNATURE = "    def animate_kawoosh(self, *, lamp=False):\n"
LEGACY_KAWOOSH_CANCEL = """            if lamp and not self.stargate.lamp_animation_active:
                return
"""
LAMP_KAWOOSH_CONTEXT = """        # The gate and Iris Lights share this method; only the lamp worker can cancel its frames.
        from threading import current_thread

        lamp_worker = current_thread() is getattr(self.stargate, "_lamp_animation_thread", None)
"""
LAMP_KAWOOSH_CANCEL = """            if lamp_worker and not self.stargate.lamp_animation_active:
                return
"""
KAWOOSH_FRAME_LOOPS = (
    "        for i in range(20):\n",
    "        for i in range(20, 128):\n",
    "        for i in range(255, 50, -2):\n",
)
LEGACY_KAWOOSH_CALL = "                manager.animate_kawoosh(lamp=True)\n"
KAWOOSH_CALL = "                manager.animate_kawoosh()\n"
LAMP_JOIN = (
    "            # An in-flight frame must finish before the gate takes the strip.\n"
    "            thread.join()\n"
)
LAMP_TIMED_JOIN = "            thread.join(timeout=0.75)\n"

KEYBOARD_EDITS = (
    (
        "from threading import Thread\n",
        "from threading import Thread\nfrom time import monotonic as lamp_monotonic\n",
    ),
    (
        "class KeyboardManager:\n",
        "class KeyboardManager:\n    LAMP_GESTURE_MAX_GAP = 2.5\n",
    ),
    (
        '        self.center_button_key = "A"\n',
        '        self.center_button_key = "A"\n'
        "        self._lamp_press_count = 0\n"
        "        self._lamp_last_press = 0.0\n",
    ),
    (
        '        # Add one for the center button ("A")\n'
        '        keyboard.add_hotkey("shift+a", lambda: self.keypress_handler(self.center_button_key))\n',
        """        center_pressed = False

        def press_center():
            nonlocal center_pressed
            if not center_pressed:
                center_pressed = True
                self.keypress_handler(self.center_button_key)

        def release_center(_event):
            nonlocal center_pressed
            center_pressed = False

        # A held key can generate repeated events without another DHD press.
        keyboard.on_release_key("a", release_center)
        keyboard.add_hotkey("shift+a", press_center)
""",
    ),
    (
        "    def enable_dhd_test( self, enable ):\n",
        "    def enable_dhd_test( self, enable ):\n        self._lamp_press_count = 0\n",
    ),
    (
        "            self.queue_center_button()\n            return\n",
        "            self.handle_dhd_lamp_center()\n            return\n",
    ),
    (
        "    def queue_symbol(self, symbol_number):\n",
        "    def queue_symbol(self, symbol_number):\n        self._lamp_press_count = 0\n",
    ),
    (
        "    def queue_center_button(self):\n",
        """    def handle_dhd_lamp_center(self):
        gate = self.stargate
        if not hasattr(gate, "lamp_mode") or gate.has_dialing_activity():
            self.queue_center_button()
            return

        self.audio.play_random_clip("DHD")
        if gate.lamp_mode:
            self._lamp_press_count = 0
            gate.set_lamp_mode(False)
            return

        now = lamp_monotonic()
        if now - self._lamp_last_press > self.LAMP_GESTURE_MAX_GAP:
            self._lamp_press_count = 0
        self._lamp_last_press = now
        self._lamp_press_count += 1
        if self._lamp_press_count == 3:
            self._lamp_press_count = 0
            gate.set_lamp_mode(True, idle_only=True)

    def queue_center_button(self):
        self._lamp_press_count = 0
""",
    ),
)


def patch_keyboard(text):
    for original, patched in KEYBOARD_EDITS:
        if patched in text:
            continue
        if original not in text:
            raise RuntimeError(f"Could not find DHD insertion point: {original.splitlines()[0]}")
        text = text.replace(original, patched, 1)
    return text


def unpatch_keyboard(text):
    for original, patched in reversed(KEYBOARD_EDITS):
        text = text.replace(patched, original, 1)
    return text
