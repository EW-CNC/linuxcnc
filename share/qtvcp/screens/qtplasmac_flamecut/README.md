# QtPlasmaC FlameCut Edition

**A customized QtPlasmaC screen for LinuxCNC 2.10, revised by EW_CNC.**

FlameCut Edition is stock QtPlasmaC with a reworked main-tab layout, extra status readouts, per-material text notes,
its own style layer and color settings, and an optional auto volts error stop with a sample log. It is a *sub-GUI*:
the handler subclasses the stock QtPlasmaC handler, so stock behavior and future stock updates are inherited and only
the differences live here. Your existing QtPlasmaC HAL files keep working because the HAL component name stays
`qtplasmac`.

> Screenshot: add one here (`screenshot_main.png`).

## What is different from stock QtPlasmaC

**Main tab**
- Status lights: machine homed, at G54 X0 Y0, program state (IDLE / RUNNING / PAUSED), and a `VOLTS OK` / `VOLTS ERROR` light.
- Velocity settings block: set feed rate over actual feed velocity, labelled in IPM or mm/min to match the machine units.
- Volt readouts: material Set V, auto sample V, and auto sample minus material Set V (signed).
- Material readouts: thickness (nearest 1/16 in. or steel gauge, or mm on a metric machine), cut amps, material type and
  cut process.
- **Load Latest** button: loads the newest `.ngc` file from a folder you choose.
- User buttons 1-10 in an operator column (default codes are inch values; a metric machine gets a mm set). Buttons 7-10 follow the column height as in stock. Buttons 11-14 always
  show and 15-20 hide by available width (20 first), not by window height.
- The WCS button reads `WCS  <system>`. The material label still opens the material selector; the velocity readout does not.

**Parameters tab**
- Material **Type** and **Cut Process** text entries, saved per material in the material file.
- **Target Error** percent (`thc_config` frame) for the optional volts_guard add-on.

**Own style and colors**
- FlameCut builds its stylesheet separately from every other QtPlasmaC screen (see [Style](#style)).
- Its Settings-tab colors and user buttons are saved in their own `.prefs` sections (`[COLOR_OPTIONS_FLAMECUT]`,
  `[BUTTONS_FLAMECUT]`), so a stock QtPlasmaC screen sharing the same `.prefs` file is not affected, and vice versa.

**Optional add-on: volts_guard** (a small realtime component, see [below](#volts_guard-add-on-optional))
- Pauses the cut when the auto volts target is too far from the material voltage.
- Logs every auto volts sample to a CSV file, with a summary tool.

## Requirements
- LinuxCNC 2.10 with stock QtPlasmaC (developed on 2.10.0~pre2).
- The 2.10 toolpath preview needs **OpenGL 3.3 core**. On older graphics hardware (OpenGL 2.1) the screen fails at
  startup with a `GL_R8` / `glTexImage2D` error. That is a LinuxCNC 2.10 requirement, not specific to this screen.
  Software rendering works: start LinuxCNC with `LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=1`.

## Files
| File | Purpose |
|------|---------|
| `qtplasmac_flamecut.ui` | Layout (stock 2.10 plus the FlameCut changes) |
| `qtplasmac_flamecut_handler.py` | Subclass of the stock `qtplasmac_handler.HandlerClass` |
| `qtplasmac_flamecut.style` | FlameCut style layer (uses the Settings-tab color words) |
| `lcnc_spark_plasma.svg`, `lcnc_sparks_flamecut.svg` | Images used by `label_79` and `label_sparks` |
| `volts_guard/` | Optional auto volts error stop and sample log |
| `examples/` | INI snippet and HAL for the volt readouts |

## Install
Into a LinuxCNC git clone (run-in-place):
```
cd ~/linuxcnc-dev
mkdir -p share/qtvcp/screens/qtplasmac_flamecut
cp qtplasmac_flamecut.ui qtplasmac_flamecut_handler.py qtplasmac_flamecut.style *.svg \
   share/qtvcp/screens/qtplasmac_flamecut/
```
`src/Makefile` installs everything under `share/qtvcp/screens/` with a wildcard, so no install rules are needed. For a
package install, put the same folder in `/usr/share/qtvcp/screens/qtplasmac_flamecut/`.

In your machine INI:
```
[DISPLAY]
DISPLAY = qtvcp -c qtplasmac qtplasmac_flamecut

[FLAMECUT]                                    ; optional
LATEST_FILE_DIR = ~/linuxcnc/nc_files         ; folder for Load Latest (default: [DISPLAY] PROGRAM_PREFIX)
```
`-c qtplasmac` keeps the HAL component name `qtplasmac`, so `qtplasmac_comp.hal` and your own HAL files still work.

## HAL for the volt readouts
The three volt readouts are HAL labels. They create the pins `qtplasmac.cut_volts_label`, `qtplasmac.target_volts_label`
and `qtplasmac.target_material_label`; connect them in a POSTGUI_HALFILE. `examples/volt_readouts_postgui.hal` does it
with one `sum2`. The arc voltage readout and the other stock readouts are connected by stock QtPlasmaC.

## volts_guard add-on (optional)
Without it the screen runs normally and the volts light reads `VOLTS GUARD OFF`.

**What it does** (only when *Use Auto Volts* is selected): when plasmac sets the target voltage from the auto volts
samples, it is compared once with the material voltage (`plasmac.cut-volts`). If it is more than **Target Error** percent
away, in either direction, the program is paused through halui and the screen light turns red. The operator fixes the
cause (usually a worn torch tip) and presses Resume. Resume does **not** accept the error: plasmac resamples, so the same
check is made again at the next cut start. There is no persist time. A Target Error of 0 turns the stop off but keeps the log.

**Install**
```
cd volts_guard
halcompile --install volts_guard.comp          # in the LinuxCNC environment; use sudo for a package install
```
Copy `volts_guard.hal` and `volts_guard_postgui.hal` to your config folder and add them **after** your other HAL lines:
```
[HAL]
HALFILE = volts_guard.hal
POSTGUI_HALFILE = volts_guard_postgui.hal
```
`volts_guard.hal` moves plasmac's pause request through the component (`unlinkp halui.program.pause`), so it must load
after `qtplasmac_comp.hal`. Check it on the bench first with `halrun -f volts_guard_test.hal`; each `show pin` line says
what to expect.

**Sample log**: every auto volts sample adds one line to `volts_guard_log.csv` in the config folder: date, time, material
number and name, thickness, amps, set volts, auto target, difference in volts and percent, `OK`/`STOP`, and the program
name. Compare the samples with each material's set voltage per material:
```
python3 volts_log_summary.py ~/linuxcnc/configs/<your config>/volts_guard_log.csv
```
A steady positive or negative average difference for a material suggests its set voltage needs adjusting.

## Material file
Two per-material keys are added to `<machine>_material.cfg` next to the stock 2.10 keys (including the stock `THICKNESS`):
| Key | Meaning |
|-----|---------|
| `TYPE` | Free-text material type |
| `CUT_PROCESS` | Free-text cut process (separate from the stock numeric `CUT_MODE`) |

Back the file up before the first run; the first read may add empty `TYPE =` / `CUT_PROCESS =` lines.

## Style
FlameCut builds its stylesheet from, in order:
1. stock `qtplasmac.style` (from the stock screen folder, so stock style updates still apply)
2. `qtplasmac_flamecut.style` (this folder)
3. `<config dir>/qtplasmac_flamecut_custom.qss` (optional per-machine tweaks, applied last)

The result is written to `<config dir>/qtplasmac_flamecut.qss`; the stock `qtplasmac.qss` and `qtplasmac_custom.qss` are
not touched or read. Colors written as `foregnd`, `highlight`, `backgnd`, `backalt` and `frames` follow the Settings-tab
pickers (defaults #ff9d00, #ffbc20, #16160e, #101214, #bbe4ff). Write real hex colors with the `#`; a color without it
makes Qt silently drop the whole declaration.

## Things to know
- **Metric machines:** thickness, feed labels, the G54 zero tolerance and the default user buttons follow the machine units. The
  logic was checked offline only; it has not been run on a real or simulated metric machine yet, so reports are welcome.
  Saved user buttons are never changed; delete the `[BUTTONS_FLAMECUT]` section of the `.prefs` file to get the defaults again.
- 2.10 enables and disables widgets through `qtvcp/lib/qtplasmac/interlock_rules.py`; the new Type / Cut Process boxes
  and the Target Error box are not in it.
- The default window size in the `.ui` is 2325x841 (minimum 1348x702); use the INI/geometry settings on smaller displays.
- There is no `languages/` folder, so the screen is English-only.
- The handler overrides these stock methods: `initialized__`, `startup_timeout`, `save_plasma_parameters`,
  `load_plasma_parameters`, `standard_stylesheet`, `size_changed`, `user_system_changed`, `change_material`,
  `read_one_material`, `write_one_material`, `save_material_file`. If a future stock release changes one of them, start there.

## Credits and license
QtPlasmaC is by Phillip A. Carter and Gregory D. Carl and is part of LinuxCNC. This edition, the handler, the layout
changes and volts_guard were revised by **EW_CNC**. Released under the GNU General Public License, version 2 or later, as
LinuxCNC. No warranty. Plasma cutting is dangerous; test any change on the bench or with the torch disabled first.
