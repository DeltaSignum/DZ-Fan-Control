# DS Fan Control

[Δ Delta Signum ↗](https://github.com/DeltaSignum) · Open Engineering

A desktop tool for editing part cooling and flow in plain-text PrusaSlicer G-code. Developed for an Artillery Sidewinder X1 with Marlin. The interface is in English.

## [⬇ Download DS Fan Control 2.0 for Windows x64](https://github.com/DeltaSignum/DZ-Fan-Control/raw/refs/heads/main/windows/DS_Fan_Control.exe)

**No installation or separate Python setup required.** Download the EXE above. The ZIP and TAR.GZ archives under v2.0.0 contain the source code.

<details>
<summary>Verify the Windows download (SHA-256)</summary>

`f3a9c9df5e24b3b626414f8478acb6121994d019067e5301d5a61f73198f603d`

</details>

## Using the app

1. Save `DS_Fan_Control.exe` in a writable folder and double-click it.
2. Load a PLA or ABS preset before enabling feature control. **All feature fan sliders start at zero.** Review each slider and flow value for your material.
3. Enable zone control for feature-specific fan and flow, layer control for overrides, or both. Layer overrides take priority over zone fan speeds. Flow stays independent.
4. Choose the original text G-code. The app writes a sibling file ending in `_FAN_V2.gcode`. Check the toolpaths and fan commands in a viewer before printing.

Keep the app in a writable folder. It stores JSON profiles in an adjacent `presets` directory.

## Example

Enter `1-2:0, 3-4:50` to turn part cooling off for the first two layers, then set it to 50% for layers 3 and 4. Layer 5 resumes the active feature's fan setting or the slicer's last fan command. A bare range such as `1-3` means 0%. Layer numbers start at 1.

## Air Loop for ABS

[See the Air Loop diagram and design notes](docs/air-loop.md). This optional duct collects warm air immediately behind the nozzle tip and returns it from the front. The concept grew out of open-frame ABS printing experiments. DS Fan Control also works with a standard fan duct.

## Scope and limitations

- Use plain text with PrusaSlicer layer and feature comments. Binary G-code is unsupported.
- The program targets the default part cooling fan (M106/M107). Commands for other numbered fans are preserved.
- Zone control inserts M221 flow commands. Flow persists until changed, including across unrecognized features. Check the end code and reset flow to your usual value when needed.
- The end of printing is estimated from the last XY move containing E. Inspect custom purge, wipe and end sequences.
- Tests use synthetic G-code. Validate on a small print before using a long job.

## Project history

The project creator developed the concept, designed the printing workflow and tested the results. DeepSeek, Copilot and ChatGPT helped write and debug the code. Version 2 combines feature controls and layer overrides in one application.

## Licenses

Copyright © 2026 Mindaugas Mickus / Delta Signum Lab

- **DS Fan Control** uses the [MIT License](LICENSE) for the application code, tests, build script and software documentation. When redistributing the software, include the copyright and permission notice. Bundled third-party components retain their own licenses.
- **Air Loop** uses [CERN-OHL-W-2.0](LICENSES/CERN-OHL-W-2.0.txt) for the [hardware design notes](docs/air-loop.md) and [diagram](docs/air-loop.png). This hardware license applies only to those two files.

## For developers

To run from source, use Python 3.10+ with Tkinter and the Python launcher. Run `py -3 FAN_CONTROL_V2.py`.

### Build the Windows executable

In PowerShell, from the folder containing this README, run

```powershell
py -3 -m pip install "pyinstaller>=6.11,<7"
.\build.bat
```

The build runs the tests and creates `dist\DS_Fan_Control.exe` with the fan icon. Copy your presets beside the executable if needed.
