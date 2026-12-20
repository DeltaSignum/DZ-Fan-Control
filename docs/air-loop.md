# Air Loop for ABS

An experimental part-cooling duct by [Delta Signum](https://github.com/DeltaSignum) for printing ABS on an open-frame printer.

![Air Loop side view. The front outlet on the right blows toward the nozzle tip. The rear intake on the left collects warm air immediately behind the tip and routes it back to the blower.](air-loop.png)

*Concept sketch, side view. Rear is on the left, front on the right. The duct path is schematic. Adapt the mounting and clearances to your toolhead.*

## How the air moves

1. The front outlet directs air toward the nozzle tip, where the fresh bead leaves the nozzle.
2. A collector immediately behind the tip picks up some of the warmed air as it passes the nozzle.
3. A duct carries that air back to the part-cooling blower, which sends it forward again.

Both openings move with the printhead. The gap around the nozzle stays open, so room air mixes with the returning air. The collector draws from the nozzle area itself.

## Why use it for ABS?

The goal is to shape the outer surface with a stronger air stream while limiting how quickly the bead cools. At the same air speed, warmer air removes less heat from the hot bead. The actual result depends on how much warm air the collector recovers and how much the duct restricts flow.

In the original ABS setup, the designer could use a higher fan setting with the warm-air return. The setup also used a full-height skirt to reduce drafts. The designer observed better layer bonding with selective cooling and flow adjustments. The contribution of the duct alone has yet to be measured.

## Using it with DS Fan Control

The duct is optional. DS Fan Control changes fan and extrusion commands in G-code. It does not measure air temperature or control the recirculated fraction. For PLA, the designer uses ordinary room-air cooling.

For an ABS trial, start with a known profile. Keep cooling low during bed adhesion, then use more air on external perimeters and less on internal perimeters and infill. Layer overrides take priority over feature fan settings. Fan percentages describe commands to the blower, not measured airflow.

To compare ducts, print the same small part with each setup. Keep filament, temperatures, fan commands, flow, skirt and print speed unchanged. Compare surface finish, corner lift and where identical samples break across layers.

Keep the hotend heatsink fan independent. Check clearance around the heater block, bed, clips and printed part throughout travel. Use components rated for the temperatures they will encounter. Provide suitable ventilation for ABS fumes. The loop recirculates air locally and provides no filtration or exhaust.

## Optional room-air inlet for filament changes

If you often switch between filaments, a small opening in the return duct upstream of the blower could let you mix in cooler room air without changing the duct. A rotating sleeve with a matching hole could act as a manual control. Align the holes to admit more room air, or rotate the sleeve to cover the opening and favor recirculation.

This idea has not been tested on the prototype. The sleeve position may also affect total airflow. If you try it, mark the positions that work for each filament and record them alongside your fan settings.

## Hardware license

Copyright © 2026 Mindaugas Mickus / Delta Signum Lab

The Air Loop design documented in this file and the [diagram](air-loop.png) are licensed under the [CERN Open Hardware Licence Version 2 – Weakly Reciprocal](../LICENSES/CERN-OHL-W-2.0.txt) (SPDX `CERN-OHL-W-2.0`). The design is provided without warranty.

[Air Loop source files](https://github.com/DeltaSignum/DZ-Fan-Control/tree/main/docs)

[Back to DS Fan Control](../README.md)
