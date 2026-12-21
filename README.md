# DS Fan Control 2.1

[Δ Delta Signum ↗](https://github.com/DeltaSignum) · Open Engineering

A desktop tool for editing part cooling and flow in plain-text PrusaSlicer G-code. Developed for an Artillery Sidewinder X1 with Marlin. The interface is in English.

## [Download DS Fan Control 2.1 for Windows x64](https://github.com/DeltaSignum/DZ-Fan-Control/raw/refs/heads/main/windows/DS_Fan_Control_2_1.exe)

Save the EXE in a writable folder and double-click it. No installation or separate Python setup is required. The app stores profiles in a neighboring `presets` folder.

[Previous Windows build (2.0)](windows/DS_Fan_Control.exe)

<details>
<summary>Verify the 2.1 download (SHA-256)</summary>

`c945ce5b190dcce7ea76f9c62ecccd53e729797f48fbd7810a20c9dbe915f81b`

</details>

## Cooling by feature

I wanted to keep the outer surface clean while experimenting with infill bonding on an open-frame ABS printer. In this example, the part being printed is itself a cooling duct.

![PrusaSlicer G-code Viewer showing the fan speed scale, red outer walls, yellow supports and blue first-layer paths](docs/fan-speed.webp)

The viewer shows commanded fan speed. The settings below show how flow can be adjusted independently. This ABS example uses 95% flow for external perimeters, 103% for other regular perimeters and 107% for internal infill. Infill cooling follows PrusaSlicer. These values are specific to this experiment.

![DS Fan Control 2.1 with the ABS profile and individual layer overrides](docs/ds-fan-control-2-1.webp)

The rule `1:0, 2:10, 3:15` sets cooling to 0%, 10% and 15% for the first three layers. The selected exception lets bridges and overhangs keep their own settings.

## Using the app

1. Start with original plain-text PrusaSlicer G-code. For Marlin printers with one extruder, choose a fan speed and flow independently for each feature. The new rows are Overhang perimeter, Gap fill and Skirt/Brim.
2. Slide fully left to **Prusa** for the slicer's fan commands. One step to the right is **0**, which turns the fan off. Type a whole percentage into Flow or select **Prusa** to follow the original flow commands.
3. Layer rules take priority over feature fan settings. Check **Exclude bridges and overhangs from layer overrides** to let Bridge infill and Overhang perimeter use their feature settings even on those layers. The exception also works with layer control alone. Flow is independent.
4. Select the input file. Inspect the new `_FAN_V21.gcode` in a viewer before printing. Verify that the slicer actually emitted `;TYPE:Overhang perimeter` where expected. This tool cannot infer overhang geometry from ordinary perimeter moves.

Copy existing JSON profiles into the adjacent `presets` folder. Missing features default to Prusa for both controls. Profiles without mode settings load with feature control on and layer overrides off. Save 2.1 profiles under new names because 2.0 does not understand Prusa values.

## Example

Enter `1-2:0, 3-4:50` to turn part cooling off for the first two layers, then set it to 50% for layers 3 and 4. Layer 5 resumes the active feature's fan setting or the slicer's last fan command. A bare range such as `1-3` means 0%. Layer numbers start at 1.

## Air Loop for ABS

[See the Air Loop diagram and design notes](docs/air-loop.md). This optional duct collects warm air immediately behind the nozzle tip and returns it from the front. The concept grew out of open-frame ABS printing experiments. DS Fan Control also works with a standard fan duct.

## Scope and limitations

- Use plain text with PrusaSlicer layer and feature comments. Binary G-code is unsupported.
- The program targets the default part cooling fan (M106/M107). Commands for other numbered fans are preserved.
- Flow values are absolute M221 percentages. When leaving a flow override or finishing the print, the app restores the most recent original M221 setting for the primary tool, assuming 100% if absent. Printer panel settings are unavailable to the file processor. The default fan is assumed off until its first command.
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

The build runs the tests and creates `dist\DS_Fan_Control_2_1.exe` with the fan icon. Copy your presets beside the executable if needed.
