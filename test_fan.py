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


class Trial21(unittest.TestCase):
    def run_print(self, source, fans, flows, rules=None, exclude=False):
        result = ''.join(process(io.StringIO(source), fans, flows, rules or {},
                                 {'matched': set()}, exclude))
        fan, flow, actual = 0, 100, []
        for line in result.splitlines():
            if line.startswith("M106 S"):
                fan = int(line.split("S")[1])
            elif line.startswith("M107"):
                fan = 0
            elif line.startswith("M221 S"):
                flow = int(line.split("S")[1])
            elif line.startswith("G1 X"):
                actual.append((fan, flow))
        self.assertEqual([x for x in result.splitlines() if x.startswith("G1")],
                         [x for x in source.splitlines() if x.startswith("G1")])
        return actual, result

    def test_return_to_original(self):
        src = ("M106 S64\nM221 S95\n;TYPE:Internal infill\nG1 X1 E1\n"
               ";TYPE:Overhang perimeter\nG1 X2 E2\n;TYPE:Gap fill\nG1 X3 E3\n"
               ";TYPE:Skirt/Brim\nG1 X4 E4\n;TYPE:Ironing\nG1 X5 E5\n")
        fans = {"Internal infill": 0, "Overhang perimeter": 100,
                "Gap fill": None, "Skirt/Brim": 0}
        flows = {"Internal infill": 107, "Overhang perimeter": None,
                 "Gap fill": 103, "Skirt/Brim": None}
        actual, _ = self.run_print(src, fans, flows)
        self.assertEqual(actual, [(0,107),(255,95),(64,103),(0,95),(64,95)])

    def test_latest_slicer_commands_and_other_tools(self):
        src = (";TYPE:Perimeter\nM106 S120\nM221 S92\nM221 T1 S88\nG1 X1 E1\n"
               ";TYPE:Custom\nG1 X2 E2\n;TYPE:Perimeter\nG1 X3 E3\nM104 S0\n")
        actual, result = self.run_print(src, {"Perimeter":70}, {"Perimeter":103})
        self.assertEqual(actual, [(179,103),(120,92),(179,103)])
        self.assertIn("\nM221 T1 S88\n", result)
        self.assertIn("M221 S92\nM107 ; DS end\nM104 S0", result)

    def test_exclude(self):
        src = ("M106 S88\n;LAYER_CHANGE\n;TYPE:Bridge infill\nG1 X1 E1\n"
               ";TYPE:Overhang perimeter\nG1 X2 E2\n;TYPE:Perimeter\nG1 X3 E3\n")
        fans = {"Bridge infill":None, "Overhang perimeter":80, "Perimeter":70}
        flows = {"Overhang perimeter":95}
        self.assertEqual(self.run_print(src, fans, flows, {1:0}, True)[0],
                         [(88,100),(204,95),(0,100)])
        self.assertEqual(self.run_print(src, fans, flows, {1:0})[0],
                         [(0,100),(0,95),(0,100)])
        self.assertEqual(self.run_print(src, {}, {}, {1:0}, True)[0],
                         [(88,100),(88,100),(0,100)])

    def test_flow_only_restore_default(self):
        actual, result = self.run_print(";TYPE:Gap fill\nG1 X2 E2", {"Gap fill":None},
                                        {"Gap fill":103})
        self.assertEqual(actual, [(0,103)])
        self.assertTrue(result.endswith("\nM221 S100\n"))
        self.assertNotIn("M10", result)

    def test_all_prusa(self):
        src = "M221 S96\n;TYPE:Gap fill\nM106 S71\nG1 X1 E1\nM107\n"
        self.assertEqual(self.run_print(src, {"Gap fill":None}, {"Gap fill":None})[1],
                         "; DS FAN v2.1\n" + src)

    def test_legacy_and_new_profile(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import MagicMock, patch
        from FAN_CONTROL_V2 import FanControlApp, FEATURES
        with tempfile.TemporaryDirectory() as folder, patch("FAN_CONTROL_V2.messagebox") as ui:
            app = MagicMock()
            app.presets_dir = Path(folder)
            app.preset_var.get.return_value = "Old"
            app.sliders = {k: MagicMock() for k in FEATURES}
            app.extrusion_multipliers = {k: MagicMock() for k in FEATURES}
            (app.presets_dir / "Old.json").write_text(json.dumps({
                "fan_settings":{"Internal infill":0}, "extrusion_multipliers":{"Internal infill":"107"}}))
            FanControlApp.load_preset(app)
            app.sliders["Overhang perimeter"].set.assert_called_with(-1)
            app.extrusion_multipliers["Gap fill"].set.assert_called_with("Prusa")
            app.sliders["Internal infill"].set.assert_called_with(0)
            app.exclude.set.assert_called_with(False)
            for k in FEATURES:
                app.sliders[k].get.return_value = -1
                app.extrusion_multipliers[k].get.return_value = "Prusa"
            app.exclude.get.return_value = True
            app.layers_var.get.return_value = "1-2:0"
            app.layer_enabled.get.return_value = app.zone_enabled.get.return_value = True
            with patch("FAN_CONTROL_V2.simpledialog.askstring", return_value="New"):
                FanControlApp.save_preset(app)
            app.preset_var.get.return_value = "New"
            FanControlApp.load_preset(app)
            app.exclude.set.assert_called_with(True)
            app.sliders["Internal infill"].set.assert_called_with(-1)
            ui.showerror.assert_not_called()
