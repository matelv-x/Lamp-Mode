import ast
from pathlib import Path
from threading import Event, Thread
from types import SimpleNamespace
import unittest

from dhd_overlay import GATE_UPDATE, KAWOOSH_SIGNATURE
from install_overlay import patch_animation, patch_stargate
from uninstall_overlay import unpatch_animation


FIXTURES = Path(__file__).resolve().parents[1] / "files/classes/StargateMilkyWay"
GATE_SOURCE = (
    "class Stargate:\n"
    "    def __init__(self):\n"
    "        self.dhd_test = False\n"
    "    def update(self):\n"
    + GATE_UPDATE
    + "            self.show_iris()\n"
    "            break\n"
)


def load_methods(source, class_name, names):
    tree = ast.parse(source)
    cls = next(node for node in tree.body
               if isinstance(node, ast.ClassDef) and node.name == class_name)
    methods = [node for node in cls.body
               if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {"Thread": Thread, "sleep": lambda seconds: None}
    exec(compile(ast.Module(body=methods, type_ignores=[]), "<overlay>", "exec"),
         namespace)
    return type(class_name, (), {name: namespace[name] for name in names})


class LampHandoffTest(unittest.TestCase):
    def test_preserves_iris_installer_anchor_and_normal_kawoosh(self):
        original = (FIXTURES / "wormhole_animation_manager.py").read_text()
        patched = patch_animation(original)
        self.assertEqual(patched.count(KAWOOSH_SIGNATURE), 1)
        self.assertEqual(patch_animation(patched), patched)

        iris_guard = (
            "        # SG1_IRIS_LIGHTS_BEGIN\n"
            "        if self.stargate.iris_lights.replace_kawoosh():\n"
            "            return\n"
            "        # SG1_IRIS_LIGHTS_END\n"
        )
        with_iris = patched.replace(KAWOOSH_SIGNATURE, KAWOOSH_SIGNATURE + iris_guard, 1)
        self.assertEqual(
            unpatch_animation(with_iris),
            unpatch_animation(patched).replace(
                KAWOOSH_SIGNATURE, KAWOOSH_SIGNATURE + iris_guard, 1
            ),
        )
        frames = []
        manager = load_methods(
            with_iris, "WormholeAnimationManager", ("animate_kawoosh",)
        )()
        manager.pixels = SimpleNamespace(fill=frames.append, show=lambda: None)
        manager.stargate = SimpleNamespace(
            iris_lights=SimpleNamespace(replace_kawoosh=lambda: False)
        )
        manager.animate_kawoosh()
        self.assertEqual(len(frames), len(range(20)) + len(range(20, 128)) + len(range(255, 50, -2)))

    def test_incoming_iris_waits_for_in_flight_kawoosh_frame(self):
        frame_started = Event()
        release_frame = Event()
        handoff_started = Event()
        iris_visible = Event()
        frames = []

        class Pixels:
            def fill(self, color):
                self.color = color

            def show(self):
                if not frame_started.is_set():
                    frame_started.set()
                    release_frame.wait()
                frames.append(self.color)

        manager_source = patch_animation(
            (FIXTURES / "wormhole_animation_manager.py").read_text()
        )
        manager = load_methods(
            manager_source, "WormholeAnimationManager", ("animate_kawoosh",)
        )()
        manager.pixels = Pixels()
        manager.clear_wormhole = lambda: None
        gate_source = patch_stargate(GATE_SOURCE)
        gate = load_methods(
            gate_source, "Stargate",
            ("set_lamp_mode", "_start_lamp_animation", "_stop_lamp_animation",
             "_run_lamp_animation", "_apply_lamp_brightness", "update",
             "has_dialing_activity"),
        )()
        gate.wh_manager = SimpleNamespace(animation_manager=manager)
        gate.log = SimpleNamespace(log=lambda message: None)
        gate.lamp_mode = True
        gate.lamp_animation = "kawoosh"
        gate.running = True
        gate.wormhole_active = False
        gate.address_buffer_outgoing = []
        gate.address_buffer_incoming = [1]
        manager.stargate = gate

        def show_iris():
            frames.append("iris")
            iris_visible.set()

        def incoming_call():
            handoff_started.set()
            gate.update()

        gate.show_iris = show_iris
        gate._start_lamp_animation()
        worker = gate._lamp_animation_thread
        incoming = Thread(target=incoming_call)
        try:
            self.assertTrue(frame_started.wait(2))
            incoming.start()
            self.assertTrue(handoff_started.wait(2))
            # The old 750 ms timeout let Iris draw while this frame was blocked.
            self.assertFalse(iris_visible.wait(1))
        finally:
            release_frame.set()
            if incoming.ident is not None:
                incoming.join(2)
            else:
                gate.set_lamp_mode(False)
            worker.join(2)

        self.assertFalse(worker.is_alive())
        self.assertFalse(incoming.is_alive())
        self.assertEqual(frames, [(0, 0, 0), "iris"])


if __name__ == "__main__":
    unittest.main()
