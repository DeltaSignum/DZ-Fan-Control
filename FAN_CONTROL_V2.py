import tkinter as tk
from tkinter import filedialog, messagebox, ttk, simpledialog
import json
import re
import sys
import tempfile
import webbrowser
from pathlib import Path


def parse_layers(s):
    out={}
    for part in s.split(','):
        m=re.fullmatch(r'(\d+)(?:-(\d+))?(?:[:=](\d+)%?)?',part.replace(' ',''))
        if not m: raise ValueError('Example: 1-2:0, 3-4:50')
        a,b,v=int(m[1]),int(m[2] or m[1]),int(m[3] or 0)
        if not 1<=a<=b<=100000 or v>100: raise ValueError(part)
        for k in range(a,b+1):
            if k in out: raise ValueError('Duplicate layer '+str(k))
            out[k]=v
    return out

def feature_key(name):
    return " ".join(name.split()).casefold()


FEATURES = (
    "External perimeter", "Perimeter", "Overhang perimeter", "Internal infill",
    "Solid infill", "Top solid infill", "Bridge infill", "Gap fill",
    "Skirt/Brim", "Support material", "Support material interface",
)
EXCEPTIONS = {"bridge infill", "overhang perimeter"}
PRUSA = "Prusa"


def percent(value, fan=False):
    if value is None or str(value).strip().casefold() == "prusa":
        return None
    number = float(value)
    if not number.is_integer() or number < 0 or (fan and number > 100):
        raise ValueError(f"Expected Prusa or a whole percentage, got {value!r}")
    return int(number)


def process(f, fans, flow, rules, stats, exclude=False):
    """Apply absolute overrides to single-extruder Marlin G-code."""
    features = {feature_key(name): name for name in fans or {}}
    last = 0
    for i, line in enumerate(f, 1):
        if line.startswith(('; DZ FAN v2', '; DS FAN v2')):
            raise ValueError('Use original G-code')
        c = line.split(';')[0].strip().upper()
        if re.match(r'G0?[123](?!\d)', c) and 'E' in c and ('X' in c or 'Y' in c):
            last = i
    if not last:
        raise ValueError('No extrusion moves')
    f.seek(0)
    yield '; DS FAN v2.1\n'
    base_fan, base_flow = 'M107', 'M221 S100'
    active_fan = active_flow = forced = mode = name = None
    role = ''
    n = shift = hits = 0
    for i, line in enumerate(f, 1):
        if i > last:
            yield line
            continue
        s = line.strip()
        m = re.match(r';LAYER:\s*(\d+)', s)
        tag = 1 if s.startswith(';LAYER_CHANGE') else 2 if m else None
        if tag and not mode:
            mode = tag
            shift = int(tag == 2 and int(m[1]) == 0)
        changed = s[:6].upper() == ';TYPE:'
        if tag and mode == tag:
            n = n + 1 if tag == 1 else int(m[1]) + shift
            forced = rules.get(n)
            if forced is not None:
                stats['matched'].add(n)
        elif changed:
            role = feature_key(s[6:])
            name = features.get(role)
            if name is not None:
                hits += 1
        else:
            c = s.split(';')[0].strip().upper()
            if re.match(r'M10[67](?!\d)', c) and not re.search(r'[IT]|P\s*0*[1-9]', c):
                base_fan = c
                if active_fan is not None:
                    line = '; DS replaced ' + line
            elif re.match(r'M221(?!\d)', c) and re.search(r'S\s*\d', c) and not re.search(r'T\s*0*[1-9]', c):
                base_flow = c
                if active_flow is not None:
                    line = '; DS replaced ' + line
            yield line
            if i == last and (active_flow is not None or active_fan is not None):
                if not line.endswith('\n'):
                    yield '\n'
                if active_flow is not None:
                    yield base_flow + '\n'
                if active_fan is not None:
                    yield 'M107 ; DS end\n'
            continue

        yield line
        if changed:
            target = flow.get(name) if name is not None else None
            if target is not None:
                yield f'M221 S{target}\n'
            elif active_flow is not None:
                yield base_flow + '\n'
            active_flow = target

        target = fans.get(name) if name is not None else None
        if forced is not None and not (exclude and role in EXCEPTIONS):
            target = forced
        if target != active_fan:
            if target is None:
                yield base_fan + '\n'
            elif target == 0:
                yield 'M107\n'
            else:
                yield f'M106 S{(255 * target + 50) // 100}\n'
            active_fan = target
    if fans and not hits:
        raise ValueError('No matching ;TYPE: zones')


class FanControlApp:
    def __init__(self, root):
        self.root = root
        self.root.title("DS Fan Control 2.1 | PrusaSlicer")
        icon = Path(__file__).with_name("fan.ico")
        if sys.platform == "win32" and icon.exists():
            self.root.iconbitmap(default=str(icon))
        self.root.geometry("800x720")
        self.root.minsize(700, 680)

        self.presets_dir = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent / "presets"
        self.presets_dir.mkdir(exist_ok=True)

        self.fan_types = FEATURES
        self.sliders = {}
        self.extrusion_multipliers = {}
        self.create_widgets()
        self.load_default_presets()
        self.layers_var.set("1-2:0, 3-4:50")

    def create_widgets(self):
        modes = ttk.LabelFrame(self.root, text="Processing options", padding=8)
        modes.pack(fill="x", padx=12, pady=(10, 4))
        self.zone_enabled = tk.BooleanVar(value=True)
        self.layer_enabled = tk.BooleanVar(value=True)
        ttk.Checkbutton(modes, text="Set fan speed and flow by feature",
                        variable=self.zone_enabled).pack(anchor="w")
        ttk.Checkbutton(modes, text="Override fan speed on selected layers",
                        variable=self.layer_enabled).pack(anchor="w")
        layer_row = ttk.Frame(modes)
        layer_row.pack(fill="x", pady=(5, 0))
        ttk.Label(layer_row, text="Layers").pack(side="left")
        self.layers_var = tk.StringVar()
        ttk.Entry(layer_row, textvariable=self.layers_var, width=28).pack(side="left", padx=5)
        ttk.Label(layer_row, text="Example 1-2:0, 3-4:50").pack(side="left")
        self.exclude = tk.BooleanVar(value=False)
        ttk.Checkbutton(modes, text="Exclude bridges and overhangs from layer overrides",
                        variable=self.exclude).pack(anchor="w", pady=(4, 0))

        self.preset_frame = tk.Frame(self.root)
        self.preset_frame.pack(pady=6)
        ttk.Label(self.preset_frame, text="Preset").pack(side=tk.LEFT)

        self.preset_var = tk.StringVar()
        self.preset_combobox = ttk.Combobox(self.preset_frame, textvariable=self.preset_var, state="readonly")
        self.preset_combobox.pack(side=tk.LEFT, padx=5)
        self.update_preset_list()

        tk.Button(self.preset_frame, text="Load", command=self.load_preset).pack(side=tk.LEFT, padx=5)
        tk.Button(self.preset_frame, text="Save as", command=self.save_preset).pack(side=tk.LEFT, padx=5)
        tk.Button(self.preset_frame, text="Delete", command=self.delete_preset).pack(side=tk.LEFT, padx=5)

        table = ttk.Frame(self.root)
        table.pack(fill="x", padx=24, pady=4)
        table.columnconfigure(1, weight=1)
        for column, title in enumerate(("Feature", "Fan (%)", "", "Flow (%)")):
            ttk.Label(table, text=title).grid(row=0, column=column, sticky="w")
        for row, name in enumerate(self.fan_types, 1):
            ttk.Label(table, text=name).grid(row=row, column=0, sticky="w", padx=(0, 16))
            value = tk.StringVar(value=PRUSA)
            slider = tk.Scale(table, from_=-1, to=100, orient=tk.HORIZONTAL,
                              showvalue=False, highlightthickness=0, length=230,
                              command=lambda v, label=value: label.set(PRUSA if int(v) < 0 else v))
            slider.set(-1)
            slider.grid(row=row, column=1, sticky="ew")
            ttk.Label(table, textvariable=value, width=7, anchor="e").grid(
                row=row, column=2, padx=(4, 16))
            self.sliders[name] = slider
            entry = ttk.Combobox(table, width=7, values=(PRUSA, "95", "100", "103", "107"))
            entry.set(PRUSA)
            entry.grid(row=row, column=3, pady=2)
            self.extrusion_multipliers[name] = entry
        ttk.Label(self.root, text="Prusa = original G-code. Slide fully left for Prusa. "
                  "Fan 0 = off. Type or select a flow value.").pack(pady=3)

        tk.Button(self.root, text="Select and process G-code", command=self.process_gcode,
                 height=2, font=('Arial', 12), bg='#4CAF50', fg='white').pack(pady=8)

        credit = ttk.Frame(self.root)
        credit.pack(pady=(0, 4))
        link = tk.Label(credit, text="Δ Delta Signum ↗", cursor="hand2",
                        fg="#006970", font=("Segoe UI", 9, "underline"), takefocus=True)
        link.pack(side="left")
        ttk.Label(credit, text=" · Open Engineering").pack(side="left")
        for event in ("<Button-1>", "<Return>", "<space>"):
            link.bind(event, self.open_project)

    def open_project(self, event=None):
        url = "https://github.com/DeltaSignum"
        try:
            if webbrowser.open_new_tab(url):
                return
        except (webbrowser.Error, OSError):
            pass
        messagebox.showinfo("Delta Signum", "Open this address in your browser:\n" + url,
                            parent=self.root)

    def load_default_presets(self):
        default_presets = {
            "ABS": {
                "fan_settings": {
                    "External perimeter": 20,
                    "Perimeter": 30,
                    "Internal infill": 60,
                    "Solid infill": 40,
                    "Top solid infill": 30,
                    "Bridge infill": 80,
                    "Support material": 70,
                    "Support material interface": 50
                },
                "extrusion_multipliers": {
                    "External perimeter": "100",
                    "Perimeter": "100",
                    "Internal infill": "100",
                    "Solid infill": "100",
                    "Top solid infill": "100",
                    "Bridge infill": "100",
                    "Support material": "100",
                    "Support material interface": "100"
                },
            },
            "PLA": {
                "fan_settings": {
                    "External perimeter": 100,
                    "Perimeter": 80,
                    "Internal infill": 100,
                    "Solid infill": 80,
                    "Top solid infill": 60,
                    "Bridge infill": 100,
                    "Support material": 100,
                    "Support material interface": 80
                },
                "extrusion_multipliers": {
                    "External perimeter": "100",
                    "Perimeter": "100",
                    "Internal infill": "100",
                    "Solid infill": "100",
                    "Top solid infill": "100",
                    "Bridge infill": "100",
                    "Support material": "100",
                    "Support material interface": "100"
                },
            }
        }

        for name, values in default_presets.items():
            preset_path = self.presets_dir / f"{name}.json"
            if not preset_path.exists():
                with open(preset_path, 'w', encoding='utf-8') as f:
                    json.dump(values, f)

        self.update_preset_list()

    def update_preset_list(self):
        presets = [f.stem for f in self.presets_dir.glob("*.json")]
        self.preset_combobox['values'] = presets

    def load_preset(self):
        preset_name = self.preset_var.get()
        if not preset_name:
            return

        try:
            with open(self.presets_dir / f"{preset_name}.json", encoding='utf-8-sig') as f:
                preset = json.load(f)

            fans = {feature_key(k): percent(v, True) for k, v in preset.get("fan_settings", {}).items()
                    if feature_key(k) in {feature_key(x) for x in self.sliders}}
            flows = {feature_key(k): percent(v) for k, v in preset.get("extrusion_multipliers", {}).items()
                     if feature_key(k) in {feature_key(x) for x in self.extrusion_multipliers}}
            for name, slider in self.sliders.items():
                v = fans.get(feature_key(name))
                slider.set(-1 if v is None else v)
            for name, entry in self.extrusion_multipliers.items():
                v = flows.get(feature_key(name))
                entry.set(PRUSA if v is None else str(v))
            self.exclude.set(bool(preset.get("exclude_bridges_overhangs", False)))
            self.layers_var.set(preset.get("layers", "1-2:0, 3-4:50"))
            self.layer_enabled.set(preset.get("layer_enabled", False))
            self.zone_enabled.set(preset.get("zone_enabled", True))

            messagebox.showinfo("Success", f"Preset '{preset_name}' loaded.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not load preset. {str(e)}")

    def save_preset(self):
        preset_name = simpledialog.askstring("Save preset", "Preset name")
        if not preset_name:
            return

        if any(c in preset_name for c in '/\\:*?"<>|') or not preset_name.strip():
            messagebox.showerror("Error", "Enter a valid file name.")
            return
        preset = {
            "fan_settings": {fan_type: (PRUSA if slider.get() == -1 else slider.get()) for fan_type, slider in self.sliders.items()},
            "extrusion_multipliers": {fan_type: entry.get() for fan_type, entry in self.extrusion_multipliers.items()},
            "layers": self.layers_var.get(),
            "layer_enabled": self.layer_enabled.get(),
            "exclude_bridges_overhangs": bool(self.exclude.get()),
            "zone_enabled": self.zone_enabled.get()
        }

        try:
            with open(self.presets_dir / f"{preset_name}.json", 'w', encoding='utf-8') as f:
                json.dump(preset, f)

            self.update_preset_list()
            messagebox.showinfo("Success", f"Preset '{preset_name}' saved.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not save preset. {str(e)}")

    def delete_preset(self):
        preset_name = self.preset_var.get()
        if not preset_name:
            return

        try:
            if not messagebox.askyesno("Delete preset", f"Delete '{preset_name}'?"):
                return
            (self.presets_dir / f"{preset_name}.json").unlink()
            self.preset_var.set("")
            self.update_preset_list()
            messagebox.showinfo("Success", f"Preset '{preset_name}' deleted.")
        except Exception as e:
            messagebox.showerror("Error", f"Could not delete preset. {str(e)}")

    def process_gcode(self):
        zones = self.zone_enabled.get()
        layers = self.layer_enabled.get()
        if not (zones or layers):
            messagebox.showerror("Error", "Select at least one processing option.")
            return
        try:
            custom_layers = parse_layers(self.layers_var.get()) if layers else {}
            fan_settings = {}
            extrusion_settings = {}
            if zones:
                for name, slider in self.sliders.items():
                    fan_settings[name] = None if slider.get() == -1 else slider.get()
                    try:
                        extrusion_settings[name] = percent(self.extrusion_multipliers[name].get())
                    except ValueError:
                        raise ValueError(f"Flow for {name} must be Prusa or a whole percentage.")
            if not layers and all(v is None for v in (*fan_settings.values(), *extrusion_settings.values())):
                raise ValueError("Choose a fan or flow override first.")
        except (ValueError, OverflowError) as e:
            messagebox.showerror("Error", f"Check your settings. {e}")
            return

        input_path = filedialog.askopenfilename(filetypes=[("G-code files", "*.gcode"), ("All files", "*.*")])
        if not input_path:
            return
        input_file = Path(input_path)
        suffix = "_FAN_V21"
        output_file = input_file.with_name(input_file.stem + suffix + '.gcode')
        if output_file.exists():
            if not messagebox.askyesno("Overwrite?", f"This file already exists.\n{output_file}\n\nOverwrite?"):
                return

        stats = {"matched": set()}
        temp_path = None
        try:
            with open(input_file, 'r', encoding='utf-8', errors='surrogateescape') as infile:
                with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', errors='surrogateescape',
                                                 dir=output_file.parent, delete=False,
                                                 prefix=output_file.stem + '_', suffix='.tmp') as outfile:
                    temp_path = Path(outfile.name)
                    outfile.writelines(process(infile, fan_settings, extrusion_settings,
                                               custom_layers, stats, self.exclude.get()))
            if layers and not stats["matched"]:
                temp_path.unlink()
                temp_path = None
                messagebox.showerror("Error", "No selected layers found. Check the layer numbers and markers. No file was saved.")
                return
            temp_path.replace(output_file)
            temp_path = None
            note = ""
            if layers:
                note = f"\n\nLayers with fan overrides: {len(stats['matched'])}"
                missed = custom_layers.keys() - stats["matched"]
                if missed:
                    note += f"\nMissing layers: {', '.join(map(str, sorted(missed)[:30]))}"
            messagebox.showinfo("Done", f"Output file\n{output_file}{note}")
        except Exception as e:
            messagebox.showerror("Error", str(e))
        finally:
            if temp_path is not None:
                try:
                    temp_path.unlink(missing_ok=True)
                except OSError:
                    pass


if __name__ == "__main__":
    root = tk.Tk()
    app = FanControlApp(root)
    root.mainloop()
