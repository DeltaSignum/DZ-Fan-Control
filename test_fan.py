import io
import unittest
from FAN_CONTROL_V2 import parse_layers, process


class FanTest(unittest.TestCase):
    def run_case(self, zones, rule, numbered=False):
        data = "G28\nM107\n"
        for i in range(5):
            data += f";LAYER:{i}\n" if numbered else ";LAYER_CHANGE\n"
            data += ";TYPE:Perimeter\nM106 S159\nM106 P1 S60\nG1 X12 E1\n"
        data += "M107\nM104 S0\nM84\n"
        result = "".join(process(io.StringIO(data), {"Perimeter":80} if zones else {},
                                 {"Perimeter":97}, parse_layers(rule), {"matched":set()}))
        self.assertTrue(result.endswith("M107\nM104 S0\nM84\n"))
        self.assertEqual(result.count("\nM106 P1 S60\n"), 5)
        self.assertEqual(result.count("M221 S97"), 5 if zones else 0)
        speeds = []
        for line in result.splitlines():
            if line.startswith("M107"):
                speed = 0
            elif line.startswith("M106 S"):
                speed = int(line[6:])
            elif line.startswith("G1 X"):
                speeds.append(speed)
        return speeds

    def test_priority(self):
        for numbered in (False, True):
            self.assertEqual(self.run_case(True, "1-2:0, 3-4:50", numbered), [0,0,128,128,204])

    def test_restore_slicer(self):
        self.assertEqual(self.run_case(False, "1-2,3-4:50"), [0,0,128,128,159])

    def test_reject_invalid(self):
        for rule in ("1:101", "3-1:0", "0:50", "2:50,2:0"):
            with self.assertRaises(ValueError):
                parse_layers(rule)

    def test_feature_fan_survives_unrelated_comments(self):
        source = ";LAYER_CHANGE\n;TYPE:Bridge infill\n;OVERHANG_FAN_START\nG1 X2 E1\n;OVERHANG_FAN_END\nG1 X3 E2\n"
        result = list(process(io.StringIO(source), {"Bridge infill": 80},
                              {"Bridge infill": 100}, {}, {"matched": set()}))
        self.assertEqual([x for x in result if x.startswith("M106")], ["M106 S204\n"])
        self.assertIn("M221 S100\n", result)

    def test_legacy_preset(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import MagicMock, patch
        from FAN_CONTROL_V2 import FanControlApp
        app = MagicMock()
        with tempfile.TemporaryDirectory() as folder, patch("FAN_CONTROL_V2.messagebox") as ui:
            app.presets_dir = Path(folder)
            app.preset_var.get.return_value = "Legacy"
            app.sliders = {"Perimeter": MagicMock()}
            app.extrusion_multipliers = {}
            old = {"Overhangai": 20, "fan_settings": {"Perimeter": 70}}
            path = app.presets_dir / "Legacy.json"
            path.write_text(json.dumps(old))
            FanControlApp.load_preset(app)
            app.sliders["Perimeter"].set.assert_called_once_with(70)
            app.sliders["Perimeter"].get.return_value = 70
            app.layers_var.get.return_value = "3-4:50"
            app.layer_enabled.get.return_value = True
            app.zone_enabled.get.return_value = True
            with patch("FAN_CONTROL_V2.simpledialog.askstring", return_value="New"):
                FanControlApp.save_preset(app)
            ui.showerror.assert_not_called()
            self.assertNotIn("Overhangai", json.loads((app.presets_dir / "New.json").read_text()))

    def test_top_solid_after_zero_fan(self):
        data = (";LAYER_CHANGE\n;TYPE:Top solid infill\nG1 X1 E1\n"
                ";LAYER_CHANGE\n;TYPE:Solid infill\nG1 X2 E2\n"
                ";TYPE:Top solid infill\nM107\nG1 X3 E3\n")
        fans = {"Solid infill": 0, "Top solid infill": 80}
        flow = {"Solid infill": 107, "Top solid infill": 95}
        result = process(io.StringIO(data), fans, flow, {1: 0}, {"matched": set()})
        speeds = []
        speed = None
        for line in result:
            if line.startswith("M107"):
                speed = 0
            elif line.startswith("M106 S"):
                speed = int(line[6:])
            elif line.startswith("G1"):
                speeds.append(speed)
        self.assertEqual(speeds, [0, 0, 204])

    def test_top_solid_label_variation(self):
        data = ";TYPE:Solid infill\nG1 X1 E1\n;TYPE:Top Solid  Infill\nG1 X2 E2\n"
        fans = {"Solid infill": 0, "Top solid infill": 80}
        flow = {"Solid infill": 107, "Top solid infill": 95}
        result = "".join(process(io.StringIO(data), fans, flow, {}, {"matched": set()}))
        self.assertIn("M221 S95\nM106 S204\nG1 X2 E2", result)
