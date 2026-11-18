# qtplasmac_flamecut

A customized QtPlasmaC screen for LinuxCNC 2.10. It is stock QtPlasmaC with a reworked layout
(`qtplasmac_flamecut.ui`), its own style layer and a handler that **subclasses** the stock handler, so only the
differences live in `qtplasmac_flamecut_handler.py` and stock handler updates are inherited.

## Files
| File | Purpose |
|------|---------|
| `qtplasmac_flamecut.ui` | Layout (stock 2.10 + the FlameCut changes) |
| `qtplasmac_flamecut_handler.py` | Subclass of the stock `qtplasmac_handler.HandlerClass` |
| `qtplasmac_flamecut.style` | FlameCut style layer (uses the Settings-tab color words) |
| `lcnc_spark_plasma.svg` | Chip image used by `label_79` |
| `lcnc_sparks_flamecut.svg` | FlameCut/QtPlasmaC logo used by `label_sparks` (3:1) |

## Install into a LinuxCNC git clone
```
cd ~/linuxcnc-dev                   # your clone
git checkout -b qtplasmac-flamecut upstream/master
mkdir -p share/qtvcp/screens/qtplasmac_flamecut
cp qtplasmac_flamecut.ui qtplasmac_flamecut_handler.py qtplasmac_flamecut.style *.svg share/qtvcp/screens/qtplasmac_flamecut/
```
`src/Makefile` installs everything under `share/qtvcp/screens/` with a wildcard, so no install rules are needed.

## Use it
In your machine INI:
```
[DISPLAY]
DISPLAY = qtvcp -c qtplasmac qtplasmac_flamecut
```
`-c qtplasmac` keeps the HAL component name `qtplasmac`, so `qtplasmac_comp.hal` and your own HAL files still work.

Optional:
```
[FLAMECUT]
LATEST_FILE_DIR = ~/linuxcnc/nc_files    ; folder for the Load Latest button (default: [DISPLAY] PROGRAM_PREFIX)
```

## What it adds
- **Status readouts**: machine homed, at G54 X0 Y0, program state, cut volts, cut feed rate, actual feed (updates live),
  cut amps and material thickness (fraction of an inch / steel gauge, or mm on a metric machine).
- **Load Latest** button: loads the newest `.ngc` from the folder above.
- **Material text entries**: `Type` and `Cut Process` on the Parameters tab, saved per material and shown on the Main tab.
- **User buttons**: 7-10 follow the height of the operator column (as stock). 11-14 always show; 15-20 hide by available
  width, 20 first, then 19 ... 15. Tune with `USER_BUTTON_MIN_WIDTH` and `USER_BUTTON_SPACING` in the handler.
- Material label / velocity readout no longer open the material selector; the WCS button reads `WCS  <system>`.

## Material file
Per-material keys written to `<machine>_material.cfg` (next to the stock keys):
| Key | Meaning |
|-----|---------|
| `THICKNESS` | Stock 2.10 thickness. A 2.9 file that used `MATERIAL_THICKNESS` needs: `sed -i 's/^MATERIAL_THICKNESS\b/THICKNESS/' <file>` |
| `TYPE` | Free-text material type |
| `CUT_PROCESS` | Free-text cut process (separate from the stock numeric `CUT_MODE`) |

Back the file up before the first run; the first read may add empty `TYPE =` / `CUT_PROCESS =` lines.

## Style
FlameCut builds its stylesheet separately from every other QtPlasmaC screen:
1. stock `qtplasmac.style` (from the stock screen folder, so stock style updates still apply)
2. `qtplasmac_flamecut.style` (this folder)
3. `<config dir>/qtplasmac_flamecut_custom.qss` (optional per-machine tweaks, applied last)

The result is written to `<config dir>/qtplasmac_flamecut.qss`; the stock `qtplasmac.qss` and `qtplasmac_custom.qss` are
not touched or read. Open that file to see exactly what was applied. Colors written as `foregnd`, `highlight`, `backgnd`,
`backalt` and `frames` follow the Settings-tab pickers, which are saved in their own `[COLOR_OPTIONS_FLAMECUT]`
section of the machine `.prefs` file (defaults: #ff9d00, #ffbc20, #16160e, #101214, #bbe4ff). Write real hex colors with
the `#`; a color without it makes Qt silently drop the whole declaration.

## Build and test in the sim
```
cd src && ./autogen.sh && ./configure --with-realtime=uspace && make -j$(nproc)
cd .. && . scripts/rip-environment
# copy a sim config from configs/sim/qtplasmac/, change its DISPLAY line as above, then:
linuxcnc <that ini>
```
Watch the terminal for AttributeError / missing-widget messages.

## Things to know
- **probe-start-height**: `RELEASE_PROBE_START_HEIGHT = True` frees `plasmac.probe-start-height` after the stock nets are made.
  Set it to `False` if your HAL does not need that.
- **Interlocks**: 2.10 enables/disables widgets via `qtvcp/lib/qtplasmac/interlock_rules.py`; the new Type / Cut Process boxes are not in it.
- **HAL labels** (`thc_error_label`, `target_material_label`, `cut_volts_label`, `target_volts_label`, `arc_voltage_label`)
  create HAL pins named after the widget; connect them in your HAL.
- The default window size in the `.ui` is 2325x841 (minimum 1348x702); use the INI/geometry settings on smaller displays.
- There is no `languages/` folder, so the screen is English-only.
