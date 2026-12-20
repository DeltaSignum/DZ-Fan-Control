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


def process(f,fans,flow,rules,stats):
    features = {feature_key(name): name for name in fans or {}}
    last=0
    for i,line in enumerate(f,1):
        if line.startswith('; DZ FAN v2'): raise ValueError('Use original G-code')
        c=line.split(';')[0].strip().upper()
        if re.match(r'G0?[123](?!\d)',c) and 'E' in c and ('X' in c or 'Y' in c):
            last=i
    if not last: raise ValueError('No extrusion moves')
    f.seek(0)
    yield '; DZ FAN v2\n'
    base='M107'
    zone=forced=active=mode=None
    n=shift=hits=0
    for i,line in enumerate(f,1):
        if i>last:
            yield line
            continue
        s=line.strip()
        m=re.match(r';LAYER:\s*(\d+)',s)
        tag=1 if s.startswith(';LAYER_CHANGE') else 2 if m else None
        if tag and not mode:
            mode=tag
            shift=int(tag==2 and int(m[1])==0)
        if tag and mode==tag:
            n=n+1 if tag==1 else int(m[1])+shift
            forced=rules.get(n)
            if forced is not None: stats['matched'].add(n)
            yield line
        elif fans and s[:6].upper() == ';TYPE:':
            name=features.get(feature_key(s[6:]))
            zone=fans.get(name)
            yield line
            if zone is not None:
                hits+=1
                yield f'M221 S{flow[name]}\n'
        else:
            c=s.split(';')[0].strip().upper()
            if re.match(r'M10[67](?!\d)',c) and not re.search(r'[IT]|P\s*0*[1-9]',c):
                base=c
                if active is not None: line='; DZ replaced '+line
            yield line
            if i==last and active is not None: yield '\nM107 ; DZ end\n'
            continue
        v=forced if forced is not None else zone
        if v is not None:
            yield f'M106 S{(255*v+50)//100}\n' if v else 'M107\n'
        elif active is not None: yield base+'\n'
        active=v
    if fans and not hits: raise ValueError('No matching ;TYPE: zones')

class FanControlApp:
    def __init__(self, root):
        self.root = root
        self.root.title("DS Fan Control 2.0 | PrusaSlicer")
        icon = Path(__file__).with_name("fan.ico")
        if sys.platform == "win32" and icon.exists():
            self.root.iconbitmap(default=str(icon))
        self.root.geometry("800x720")
        self.root.minsize(700, 680)

        self.presets_dir = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent / "presets"
        self.presets_dir.mkdir(exist_ok=True)

        self.fan_types = [
            "External perimeter",
            "Perimeter",
            "Internal infill",
            "Solid infill",
            "Top solid infill",
            "Bridge infill",
            "Support material",
            "Support material interface"
        ]

        self.sliders = {}
        self.extrusion_multipliers = {}
        self.create_widgets()
        self.load_default_presets()
        self.layers_var.set("1-2:0, 3-4:50")
        self.layer_enabled.set(True)
        self.zone_enabled.set(False)

    def create_widgets(self):
        modes = ttk.LabelFrame(self.root, text="Processing options", padding=8)
        modes.pack(fill="x", padx=12, pady=(10, 4))
        self.zone_enabled = tk.BooleanVar(value=True)
        self.layer_enabled = tk.BooleanVar(value=False)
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
        tk.Label(self.root, text="Presets").pack(pady=5)

        self.preset_frame = tk.Frame(self.root)
        self.preset_frame.pack()

        self.preset_var = tk.StringVar()
        self.preset_combobox = ttk.Combobox(self.preset_frame, textvariable=self.preset_var, state="readonly")
        self.preset_combobox.pack(side=tk.LEFT, padx=5)
        self.update_preset_list()

        tk.Button(self.preset_frame, text="Load", command=self.load_preset).pack(side=tk.LEFT, padx=5)
        tk.Button(self.preset_frame, text="Save as", command=self.save_preset).pack(side=tk.LEFT, padx=5)
        tk.Button(self.preset_frame, text="Delete", command=self.delete_preset).pack(side=tk.LEFT, padx=5)

        ttk.Label(self.root, text="Fan speed (%) and flow (%) by feature").pack()
        self.sliders_frame = tk.Frame(self.root)
        self.sliders_frame.pack(pady=10)

        for fan_type in self.fan_types:
            frame = tk.Frame(self.sliders_frame)
            frame.pack(fill=tk.X, padx=5, pady=2)

            tk.Label(frame, text=fan_type, width=26, anchor='w').pack(side=tk.LEFT)
            slider = tk.Scale(frame, from_=0, to=100, orient=tk.HORIZONTAL, length=300)
            slider.pack(side=tk.LEFT)
            self.sliders[fan_type] = slider

            tk.Label(frame, text="Flow (%)", width=8).pack(side=tk.LEFT)
            extrusion_entry = tk.Entry(frame, width=5)
            extrusion_entry.insert(0, "100")
            extrusion_entry.pack(side=tk.LEFT)
            self.extrusion_multipliers[fan_type] = extrusion_entry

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

            features = {feature_key(name): name for name in self.sliders}
            # Load fan settings
            for fan_type, value in preset.get("fan_settings", {}).items():
                fan_type = features.get(feature_key(fan_type), fan_type)
                if fan_type in self.sliders:
                    self.sliders[fan_type].set(value)

            # Load extrusion multipliers
            for fan_type, value in preset.get("extrusion_multipliers", {}).items():
                fan_type = features.get(feature_key(fan_type), fan_type)
                if fan_type in self.extrusion_multipliers:
                    self.extrusion_multipliers[fan_type].delete(0, tk.END)
                    self.extrusion_multipliers[fan_type].insert(0, value)

            if "layers" in preset:
                self.layers_var.set(preset["layers"])
            if "layer_enabled" in preset:
                self.layer_enabled.set(preset["layer_enabled"])
            if "zone_enabled" in preset:
                self.zone_enabled.set(preset["zone_enabled"])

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
            "fan_settings": {fan_type: slider.get() for fan_type, slider in self.sliders.items()},
            "extrusion_multipliers": {fan_type: entry.get() for fan_type, entry in self.extrusion_multipliers.items()},
            "layers": self.layers_var.get(),
            "layer_enabled": self.layer_enabled.get(),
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
            fan_settings = {name: slider.get() for name, slider in self.sliders.items()}
            extrusion_settings = {}
            if zones:
                for name, entry in self.extrusion_multipliers.items():
                    value = int(float(entry.get()))
                    if value < 0:
                        raise ValueError(f"Flow for {name} cannot be negative.")
                    extrusion_settings[name] = value
        except (ValueError, OverflowError) as e:
            messagebox.showerror("Error", f"Check your settings. {e}")
            return

        input_path = filedialog.askopenfilename(filetypes=[("G-code files", "*.gcode"), ("All files", "*.*")])
        if not input_path:
            return
        input_file = Path(input_path)
        suffix = "_FAN_V2"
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
                    outfile.writelines(process(infile,fan_settings if zones else {},extrusion_settings,custom_layers,stats))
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
