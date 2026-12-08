Title: QtPlasmaC FlameCut Edition (sub-GUI for 2.10): extra status lights, per-material notes, auto volts error stop + sample log

Hi all,

I run a plasma table and have been customizing QtPlasmaC for my own machine. I cleaned it up and I'm sharing it as a
sub-GUI called "FlameCut Edition". It subclasses the stock handler, so stock behavior and stock updates carry over and
your existing HAL files keep working (`DISPLAY = qtvcp -c qtplasmac qtplasmac_flamecut`).

What it adds:
- Main tab status lights: homed, at G54 X0 Y0, program state, volts OK/ERROR
- Set vs actual feed block, volt readouts (material set V, auto sample V, difference)
- Material thickness (fraction or gauge), amps, type and cut process readouts; Type and Cut Process notes per material
- Load Latest button, user buttons that hide by available width
- Own style layer and color/button prefs sections, so a stock QtPlasmaC screen on the same .prefs file is not touched
- Optional volts_guard: when Use Auto Volts is on, pauses the cut if the auto sample is more than X% from the material
  voltage (resume does not accept it, a bad tip has to be fixed), and logs every sample to a CSV with a per-material summary

Tested on: LinuxCNC 2.10.0~pre2, Mesa 5i25 / 7i76, plasma <your torch/THC setup>.
Not tested: metric machines (units are handled in the code, but I have only checked that logic offline; a metric tester would be very welcome), <PMX485 etc. - say what you did not try>.

Screenshots: <attach main tab, Parameters tab>
Files / README: <link to repo or zip>

Note for anyone on older graphics: 2.10's preview needs OpenGL 3.3 core; `LIBGL_ALWAYS_SOFTWARE=1` works as a workaround.

Feedback and bug reports welcome. Not affiliated with the QtPlasmaC authors; their work is the base of all of this.
