# DS Fan Control

[Δ Delta Signum ↗](https://github.com/DeltaSignum) · Open Engineering

A desktop tool for editing part cooling and flow in plain-text PrusaSlicer G-code. Developed for an Artillery Sidewinder X1 with Marlin. The interface is in English.

## Air Loop for ABS

[See the Air Loop diagram and design notes](docs/air-loop.md). This optional duct collects warm air immediately behind the nozzle tip and returns it from the front. The concept grew out of open-frame ABS printing experiments. DS Fan Control also works with a standard fan duct.

## Example

Enter `1-2:0, 3-4:50` to turn part cooling off for the first two layers, then set it to 50% for layers 3 and 4. Layer 5 resumes the active feature's fan setting or the slicer's last fan command. A bare range such as `1-3` means 0%. Layer numbers start at 1.

## Using the app

1. Run `py -3 FAN_CONTROL_V2.py` with Python 3.10+ and Tkinter, or build the Windows executable below.
2. Load a PLA or ABS preset before enabling feature control. **All feature fan sliders start at zero.** Review each slider and flow value for your material.
3. Enable zone control for feature-specific fan and flow, layer control for overrides, or both. Layer overrides take priority over zone fan speeds. Flow stays independent.
4. Choose the original text G-code. The app writes a sibling file ending in `_FAN_V2.gcode`. Check the toolpaths and fan commands in a viewer before printing.

Keep the app in a writable folder. It stores JSON profiles in an adjacent `presets` directory.

## Windows build

Install Python with Tkinter and the Python launcher. In PowerShell, from the folder containing this README, run

```powershell
py -3 -m pip install "pyinstaller>=6.11,<7"
.\build.bat
```

The build runs the tests and creates `dist\DS_Fan_Control.exe` with the fan icon. Copy your presets beside the executable if needed.

## Scope and limitations

- Use plain text with PrusaSlicer layer and feature comments. Binary G-code is unsupported.
- The program targets the default part cooling fan (M106/M107). Commands for other numbered fans are preserved.
- Zone control inserts M221 flow commands. Flow persists until changed, including across unrecognized features. Check the end code and reset flow to your usual value when needed.
- The end of printing is estimated from the last XY move containing E. Inspect custom purge, wipe and end sequences.
- Tests use synthetic G-code. Validate on a small print before using a long job.

## Project history

The project creator developed the concept, designed the printing workflow and tested the results. DeepSeek, Copilot and ChatGPT helped write and debug the code. Version 2 combines feature controls and layer overrides in one application.
