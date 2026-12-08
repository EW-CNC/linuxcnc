'''
qtplasmac_flamecut_handler.py

QtPlasmaC "FlameCut" screen: stock QtPlasmaC with a customized layout (qtplasmac_flamecut.ui)
plus a few extra status readouts.  This handler *subclasses* the stock QtPlasmaC handler, so
all stock behavior and future stock handler updates are inherited; only the differences live here.

Added behavior
  - labelMachineHomed, labelAtG54Zero, programStateLabel, labelCutFeedRate (set feed; feed labels show IPM or mm/min),
    cut_amps_dro and material_thickness_dro readouts
  - optional volts_guard add-on (see the volts_guard folder): VOLTS OK / VOLTS ERROR label (labelVoltsError), the
    Target Error percent setting on the Parameters tab (volts_target_limit, saved in the .prefs file) and a CSV log
    of every auto volts sample (<config>/volts_guard_log.csv).  Without the add-on the label reads VOLTS GUARD OFF
    and nothing else changes
  - btnLoadLatest: loads the newest .ngc file from a folder
  - user buttons: 7-10 follow the height of the operator column (as stock); 11-14 always show; 15-20 hide by
    available width (20 first, then 19 ... 16, then 15), not by window height
  - WCS button text is 'WCS  <system>'
  - material label / velocity readout no longer open the material selector (material_label still does)
  - material 'Type' and 'Cut Process' text entries on the Parameters tab (material_type, material_cut_process_text), saved as
    TYPE= and CUT_PROCESS= in the material file, and shown on the Main tab (material_type_dro between the Thickness
    and Plasma Cut Amp readouts, material_cut_process_dro right of Plasma Cut Amp)
  - user buttons start with FlameCut defaults (inch values, or the metric set on a metric machine), kept in their own [BUTTONS_FLAMECUT] prefs section so they never mix
    with a stock QtPlasmaC screen sharing the same .prefs file (editable on the Settings tab as usual)
  - own style: stock qtplasmac.style + qtplasmac_flamecut.style, written to <config>/qtplasmac_flamecut.qss,
    with its own color settings ([COLOR_OPTIONS_FLAMECUT] in the .prefs file) edited on the Settings tab

License: GPL-2.0-or-later, as LinuxCNC.  FlameCut edition by EW_CNC.

Optional INI settings
  [FLAMECUT]
  LATEST_FILE_DIR = ~/linuxcnc/nc_files     (default: [DISPLAY] PROGRAM_PREFIX, then ~/linuxcnc/nc_files)

Use in the INI (the -c keeps the HAL component name 'qtplasmac' so stock HAL files keep working):
  DISPLAY = qtvcp -c qtplasmac qtplasmac_flamecut
'''
import os
import sys
import glob
import csv
import datetime
from fractions import Fraction

# make the stock qtplasmac handler importable: sibling folder in the source tree / install,
# then the usual system location
_here = os.path.dirname(os.path.abspath(__file__))
_candidates = [os.path.join(_here, '..', 'qtplasmac')]
if os.environ.get('LINUXCNC_HOME'):
    _candidates.append(os.path.join(os.environ['LINUXCNC_HOME'], 'share', 'qtvcp', 'screens', 'qtplasmac'))
_candidates.append('/usr/share/qtvcp/screens/qtplasmac')
for _c in _candidates:
    _c = os.path.abspath(_c)
    if os.path.isfile(os.path.join(_c, 'qtplasmac_handler.py')):
        if _c not in sys.path:
            sys.path.append(_c)
        break
else:
    raise ImportError('qtplasmac_flamecut: cannot find the stock qtplasmac_handler.py in: ' + ', '.join(_candidates))

import hal
import linuxcnc
from qtpy import QtCore
import qtplasmac_handler as stock
from qtplasmac_handler import HandlerClass as StockHandlerClass

STATUS = stock.STATUS
ACTION = stock.ACTION
_translate = stock._translate
GAUGES = {
    7: 0.1793, 8: 0.1644, 9: 0.1495, 10: 0.1345, 11: 0.1196, 12: 0.1046, 13: 0.0897, 14: 0.0747,
    15: 0.0673, 16: 0.0598, 17: 0.0538, 18: 0.0478, 19: 0.0418, 20: 0.0359, 21: 0.0329, 22: 0.0299,
    23: 0.0269, 24: 0.0239, 25: 0.0209, 26: 0.0179, 27: 0.0164, 28: 0.0149, 29: 0.0135, 30: 0.0120,
}

class _ResizeFilter(QtCore.QObject):
    '''Calls a function (deferred until the layout has settled) when a widget is resized.'''
    def __init__(self, widget, callback):
        super().__init__(widget)
        self.callback = callback

    def eventFilter(self, obj, event):
        if event.type() == QtCore.QEvent.Resize:
            QtCore.QTimer.singleShot(0, self.callback)
        return False


# FlameCut keeps its user buttons in their own [BUTTONS_FLAMECUT] section of the machine .prefs file (the stock [BUTTONS]
# section is never read or written by this screen), so it cannot change the buttons of a stock QtPlasmaC screen that
# shares the same .prefs file, and vice versa.
# These buttons are used until a button is saved on the Settings tab; after that the saved value is always used.
# To restore these defaults, delete the [BUTTONS_FLAMECUT] section from the .prefs file.
BUTTONS_SECTION = 'BUTTONS_FLAMECUT'
DEFAULT_USER_BUTTONS = {
    1: ('Go To\\Load Position', 'G4 P1.5 \\ G53 G0 Z[{AXIS_Z MAX_LIMIT} - 0.25] \\ G53 G1 X40 Y40 F200 \\ M65 P0'),
    2: ('Single Cut', 'single-cut'),
    3: ('Framing', 'framing usecurrentzheight F100'),
    4: ('Normal Cut\\Pierce Only', 'cut-type'),
    5: ('Change Consumables', 'change-consumables X10 Y10 F200'),
    6: ('Ohmic\\Test', 'ohmic-test'),
    7: ('Probe\\Test', 'probe-test 6'),
    8: ('Torch\\Pulse', 'torch-pulse 0.5'),
    9: ('User Manual', 'user-manual'),
    10: ('Offset Viewer', 'offsets-view'),
    11: ('Rapid to\\Touchoff Area', 'G53 G0 X10 Y10'),
}
# the same buttons for a metric machine (mm); only the buttons that contain lengths or feed rates differ
METRIC_USER_BUTTON_CODES = {
    1: 'G4 P1.5 \\ G53 G0 Z[{AXIS_Z MAX_LIMIT} - 6] \\ G53 G1 X1000 Y1000 F5000 \\ M65 P0',
    3: 'framing usecurrentzheight F2500',
    5: 'change-consumables X250 Y250 F5000',
    11: 'G53 G0 X250 Y250',
}


class FlamecutPrefs:
    '''Thin wrapper around the stock prefs object: Settings-tab colors are stored in their own section
    so FlameCut colors do not affect (or get affected by) other QtPlasmaC screens on the same machine.'''
    SECTION = 'COLOR_OPTIONS_FLAMECUT'
    DEFAULTS = {
        'Foreground': '#ff9d00', 'Highlight': '#ffbc20', 'LED': '#ffee06',
        'Background': '#16160e', 'Background Alt': '#101214', 'Frames': '#bbe4ff',
        'Estop': '#ff0000', 'Disabled': '#b0b0b0', 'Preview': '#000000',
    }

    def __init__(self, prefs, metric=False):
        self._prefs = prefs
        self._metric = metric

    def getpref(self, opt, default=None, type=bool, section='DEFAULT'):
        if section == 'COLOR_OPTIONS':
            return self._prefs.getpref(opt, self.DEFAULTS.get(opt, default), type, self.SECTION)
        if section == 'BUTTONS':
            # '3 Name' / '3 Code': the default is only used when FlameCut's own section has no entry yet
            section = BUTTONS_SECTION
            number, _, field = opt.partition(' ')
            if number.isdigit() and int(number) in DEFAULT_USER_BUTTONS and field in ('Name', 'Code'):
                default = DEFAULT_USER_BUTTONS[int(number)][0 if field == 'Name' else 1]
                if self._metric and field == 'Code':
                    default = METRIC_USER_BUTTON_CODES.get(int(number), default)
        return self._prefs.getpref(opt, default, type, section)

    def putpref(self, opt, value, type=bool, section='DEFAULT'):
        if section == 'COLOR_OPTIONS':
            section = self.SECTION
        elif section == 'BUTTONS':
            section = BUTTONS_SECTION
        return self._prefs.putpref(opt, value, type, section)

    def __getattr__(self, name):
        return getattr(self._prefs, name)


class HandlerClass(StockHandlerClass):
    # machine-homed label styles
    HOMED_STYLE = 'QLabel { background-color: blue; color: white; }'
    NOT_HOMED_STYLE = 'QLabel { background-color: red; color: white; }'
    # volts_guard error label: inactive looks disabled, active is red
    VOLTS_OK_STYLE = 'QLabel { background-color: palette(window); color: palette(mid); }'
    VOLTS_ERROR_STYLE = 'QLabel { background-color: red; color: white; }'
    # a thickness within this many inches of a fraction / steel gauge is shown as that fraction / gauge
    THICKNESS_TOLERANCE = 0.004
    # user buttons 11-15: a button is only kept if it can have at least this many pixels of width, plus the spacing
    # between buttons; raise USER_BUTTON_MIN_WIDTH if buttons still look crowded, lower it to keep more buttons
    USER_BUTTON_MIN_WIDTH = 60
    USER_BUTTON_SPACING = 2

    # ---- hooks into the stock handler -------------------------------------------------------------------------
    def initialized__(self):
        super().initialized__()
        self.flamecut_setup()

    def set_signal_connections(self):
        # stock makes its label click connections here, from startup_timeout(), which is after initialized__()
        super().set_signal_connections()
        # the velocity label and readout should not open the material selector (material_label keeps that behavior)
        for name in ('velocity_label', 'velocity_show'):
            widget = self.w[name]
            for child in widget.children():
                if type(child).__name__ == 'Filter':
                    widget.removeEventFilter(child)
        # the label text is owned by stock: VEL: normally, VEL@60%: while the velocity is reduced; show it from the start
        self.vel_reduct()

    def startup_timeout(self):
        super().startup_timeout()
        self.update_program_state_label()
        self.update_machine_labels()
        self.update_cut_feed_rate_label()

    # ---- volts_guard settings (Parameters tab, thc_config frame) ----------------------------------------------
    # the widget HAL pins qtplasmac.<name>-f are connected to volts-guard.0 in volts_guard_postgui.hal
    def save_plasma_parameters(self):
        super().save_plasma_parameters()
        self.PREFS.putpref('Volts Target Error', self.w.volts_target_limit.value(), float, 'PLASMA_PARAMETERS')

    def load_plasma_parameters(self):
        super().load_plasma_parameters()
        self.w.volts_target_limit.setValue(self.PREFS.getpref('Volts Target Error', 10.0, float, 'PLASMA_PARAMETERS'))

    # ---- FlameCut style: separate from every other QtPlasmaC screen -------------------------------------------
    # stock set_color_styles() assigns self.styleSheetFile = <config>/qtplasmac.qss; keep this screen's output separate
    @property
    def styleSheetFile(self):
        return os.path.join(self.PATHS.CONFIGPATH, 'qtplasmac_flamecut.qss')

    @styleSheetFile.setter
    def styleSheetFile(self, value):
        pass

    # the Settings tab colors are saved through self.PREFS; give FlameCut its own color section and defaults
    @property
    def PREFS(self):
        return getattr(self, '_flamecutPrefs', None)

    @PREFS.setter
    def PREFS(self, value):
        # stock sets self.units ('in' or the INI LINEAR_UNITS text) before it opens the prefs file
        self._flamecutPrefs = FlamecutPrefs(value, getattr(self, 'units', 'in') != 'in') if value is not None else None

    def standard_stylesheet(self):
        stockStyle = os.path.join(os.path.dirname(os.path.abspath(stock.__file__)), 'qtplasmac.style')
        ownStyle = os.path.join(_here, 'qtplasmac_flamecut.style')
        userStyle = os.path.join(self.PATHS.CONFIGPATH, 'qtplasmac_flamecut_custom.qss')  # optional, applied last
        lines = []
        for path, required in ((stockStyle, True), (ownStyle, True), (userStyle, False)):
            if os.path.isfile(path):
                with open(path, 'r') as inFile:
                    lines += inFile.readlines()
                if lines and not lines[-1].endswith('\n'):
                    lines[-1] += '\n'
            elif required:
                raise FileNotFoundError(f'qtplasmac_flamecut: missing style file {path}')
        elementColorMap = {
            'backalt': self.w.color_backgalt.styleSheet().split(':')[1].strip(),
            'backgnd': self.w.color_backgrnd.styleSheet().split(':')[1].strip(),
            'e-stop': self.w.color_estop.styleSheet().split(':')[1].strip(),
            'foregnd': self.w.color_foregrnd.styleSheet().split(':')[1].strip(),
            'frames': self.w.color_frams.styleSheet().split(':')[1].strip(),
            'highlight': self.w.color_foregalt.styleSheet().split(':')[1].strip(),
            'inactive': self.w.color_disabled.styleSheet().split(':')[1].strip(),
            'l-e-d': self.w.color_led.styleSheet().split(':')[1].strip(),
            'prevu': self.w.color_preview.styleSheet().split(':')[1].strip()
            }
        with open(self.styleSheetFile, 'w') as outFile:
            for line in lines:
                for element, color in elementColorMap.items():
                    if element in line:
                        line = line.replace(element, color)
                outFile.write(line)

    # ---- user buttons: height rule for the operator column, width rule for the two horizontal rows ----------
    def size_changed(self, object):
        # stock calls this with button_frame when it is resized.  In the FlameCut layout button_frame only holds
        # buttons 1-10 in a vertical column, so only buttons 7-10 depend on its height (same thresholds as stock).
        # Buttons 11-20 are two horizontal rows under the preview and depend on width (update_user_button_rows).
        if not self.landscape:
            return super().size_changed(object)
        rows = int((object.height() - 24) / (self.w.file_edit.height() + 4))
        if rows <= 4:
            self.buttons_hide(7, 10)
        elif rows == 5:
            self.buttons_hide(9, 10)
            self.buttons_show(7, 8)
        else:
            self.buttons_show(7, 10)

    def update_user_button_rows(self):
        # Layout (left to right):  button_row_3 = 20 19 18 17 16 15   |   button_row_2 = 14 13 12 11
        # Buttons 11-14 (button_row_2, fixed minimum width) always show.  When the width shrinks, buttons 15-20 hide
        # from the LEFT: 20 first, then 19, 18, 17, 16 and finally 15.  A button is only kept while it can have at
        # least USER_BUTTON_MIN_WIDTH pixels.
        frame = self.w.user_button_frame
        margins = frame.layout().contentsMargins()
        avail = frame.contentsRect().width() - margins.left() - margins.right()
        keep = [15, 16, 17, 18, 19, 20]  # in the order they are kept, so 20 is the first to hide
        used = self._row2_min
        count = 0
        for n in keep:
            b = self.w[f'button_{n}']
            need = max(b.minimumWidth(), self.USER_BUTTON_MIN_WIDTH if b.maximumWidth() > b.minimumWidth() else 0)
            if used + need + self.USER_BUTTON_SPACING > avail:
                break
            used += need + self.USER_BUTTON_SPACING
            count += 1
        for n in (11, 12, 13, 14):
            self.w[f'button_{n}'].show()
        for i, n in enumerate(keep):
            self.w[f'button_{n}'].setVisible(i < count)

    def user_system_changed(self, obj, data):
        super().user_system_changed(obj, data)
        self.w.wcs_button.setText(self.w.wcs_button.text().replace('\n', '  '))

    def change_material(self, matNum):
        super().change_material(matNum)
        self._activeMaterial = matNum
        self.w.cut_amps_dro.setText(f'{self.materialDict[matNum][8]:g} A')
        self.w.material_thickness_dro.setText(self.thickness_text(float(self.materialDict[matNum][13])))
        self.show_material_texts(matNum)

    # ---- extra per-material text entries (saved as KEY=... in each [MATERIAL_NUMBER_n] section of the material file) ----
    # (file key, entry box on the Parameters tab, readout on the Main tab); kept in their own dict so the stock
    # material lists (and their indexes) are unchanged.  CUT_PROCESS is a free-text note and is separate from the
    # stock numeric CUT_MODE (cut_mode spinbox).
    MATERIAL_TEXTS = (
        ('TYPE', 'material_type', 'material_type_dro'),
        ('CUT_PROCESS', 'material_cut_process_text', 'material_cut_process_dro'),
    )
    _savingMaterial = False

    def material_texts(self):
        if not hasattr(self, '_materialTexts'):
            self._materialTexts = {}
        return self._materialTexts

    def current_material_number(self):
        text = self.w.materials_box.currentText()
        return int(text.split(': ', 1)[0]) if text else None

    def show_material_texts(self, matNum):
        texts = self.material_texts().get(matNum, {})
        for key, entry, readout in self.MATERIAL_TEXTS:
            self.w[entry].setText(texts.get(key, ''))
            self.w[readout].setText(texts.get(key, ''))

    def read_one_material(self, section):
        mat = super().read_one_material(section)
        texts = self.material_texts().setdefault(mat[0], {})
        for key, entry, readout in self.MATERIAL_TEXTS:
            texts[key] = self.MATS.getpref(key, '', str, section)
        return mat

    def write_one_material(self, mat):
        super().write_one_material(mat)
        section = f'MATERIAL_NUMBER_{mat[0]}'
        current = self.current_material_number()
        texts = self.material_texts().setdefault(mat[0], {})
        for key, entry, readout in self.MATERIAL_TEXTS:
            if self._savingMaterial:
                # saving the displayed material: use what is in the entry box
                text = self.w[entry].text().strip()
            else:
                # new material (copy of the selected one) or default creation: copy the selected material's text
                text = self.material_texts().get(current, {}).get(key, '') if current is not None else ''
            self.MATS.putpref(key, text, str, section)
            texts[key] = text

    def save_material_file(self, matNum, index):
        self._savingMaterial = True
        try:
            super().save_material_file(matNum, index)
        finally:
            self._savingMaterial = False

    # ---- flamecut additions ----------------------------------------------------------------------------------
    def flamecut_setup(self):
        # re-evaluate which user buttons (11-20) fit whenever their frame changes width
        self._row2_min = self.w.button_row_2.minimumWidth()
        self._userButtonFilter = _ResizeFilter(self.w.user_button_frame, self.update_user_button_rows)
        self.w.user_button_frame.installEventFilter(self._userButtonFilter)
        QtCore.QTimer.singleShot(0, self.update_user_button_rows)
        self.w.btnLoadLatest.clicked.connect(self.load_latest_button_clicked)
        # the feed labels are saved with IPM in the .ui; show the machine's units instead
        if self.units != 'in':
            self.w.cut_feed_label.setText(self.w.cut_feed_label.text().replace('IPM', 'mm/min'))
        self.w.cut_feed_rate.valueChanged.connect(lambda *_: self.update_cut_feed_rate_label())
        STATUS.connect('current-position', self.at_zero_position)
        STATUS.connect('periodic', lambda w: self.update_live_labels())
        STATUS.connect('all-homed', lambda w: self.set_homed_label(True))
        STATUS.connect('not-all-homed', lambda w, joints: self.set_homed_label(False))
        self.w.programStateLabel.setAutoFillBackground(True)
        self.update_cut_feed_rate_label()

    def set_label(self, label, text, style=None):
        # only touch a label when its text or style actually changed (these run many times a second)
        cache = self.__dict__.setdefault('_labelCache', {})
        key = (text, style)
        if cache.get(label.objectName()) == key:
            return
        cache[label.objectName()] = key
        label.setText(text)
        if style is not None:
            label.setStyleSheet(style)

    def update_live_labels(self):
        self.update_program_state_label()
        self.log_volts_sample()
        self.update_volts_error_label()

    def set_homed_label(self, homed):
        if homed:
            self.set_label(self.w.labelMachineHomed, 'HOMED', self.HOMED_STYLE)
        else:
            self.set_label(self.w.labelMachineHomed, 'NOT HOMED', self.NOT_HOMED_STYLE)

    # ---- volts_guard sample log: one line per auto volts sample, in <config folder>/volts_guard_log.csv ----------------
    # volts_log_summary.py compares the samples with each material's set voltage
    VOLTS_LOG_NAME = 'volts_guard_log.csv'
    VOLTS_LOG_HEADER = ['date', 'time', 'material', 'name', 'thickness', 'amps', 'set_volts', 'auto_target',
                        'diff_volts', 'diff_percent', 'result', 'program']

    def volts_guard_loaded(self):
        # the optional volts_guard component is looked for once; without it no HAL reads are made every 100 ms
        if not hasattr(self, '_vgLoaded'):
            try:
                hal.get_value('volts-guard.0.sample-count')
                self._vgLoaded = True
            except Exception:
                self._vgLoaded = False
        return self._vgLoaded

    def log_volts_sample(self):
        if not self.volts_guard_loaded():
            return
        count = int(hal.get_value('volts-guard.0.sample-count'))
        last = getattr(self, '_vgCount', None)
        self._vgCount = count
        if last is None or count == last:
            return
        try:
            target = hal.get_value('volts-guard.0.sample-target')
            setv = hal.get_value('volts-guard.0.sample-cut')
            mat = getattr(self, '_activeMaterial', None)
            data = self.materialDict.get(mat, None)
            name = data[0] if data else ''
            thickness = self.thickness_text(float(data[13])) if data else ''
            amps = f'{data[8]:g}' if data else ''
            diff = target - setv
            pct = diff * 100.0 / setv if setv else 0.0
            limit = self.w.volts_target_limit.value()
            result = 'STOP' if limit > 0 and abs(pct) > limit else 'OK'
            try:
                program = os.path.basename(STATUS.stat.file or '')
            except Exception:
                program = ''
            now = datetime.datetime.now()
            row = [now.strftime('%Y-%m-%d'), now.strftime('%H:%M:%S'), mat if mat is not None else '', name, thickness,
                   amps, f'{setv:.1f}', f'{target:.1f}', f'{diff:+.1f}', f'{pct:+.1f}', result, program]
            path = os.path.join(self.PATHS.CONFIGPATH, self.VOLTS_LOG_NAME)
            new = not os.path.isfile(path)
            with open(path, 'a', newline='') as logFile:
                writer = csv.writer(logFile)
                if new:
                    writer.writerow(self.VOLTS_LOG_HEADER)
                writer.writerow(row)
        except Exception as e:
            if not getattr(self, '_vgLogError', False):  # report once
                self._vgLogError = True
                print('volts_guard log failed:', e)

    def update_volts_error_label(self):
        # volts_guard.0.error is true from the stop until the operator resumes
        if not self.volts_guard_loaded():
            self.set_label(self.w.labelVoltsError, 'VOLTS GUARD OFF', self.VOLTS_OK_STYLE)
        elif hal.get_value('volts-guard.0.error'):
            self.set_label(self.w.labelVoltsError, 'VOLTS ERROR', self.VOLTS_ERROR_STYLE)
        else:
            self.set_label(self.w.labelVoltsError, 'VOLTS OK', self.VOLTS_OK_STYLE)

    def update_machine_labels(self):
        self.set_homed_label(STATUS.is_all_homed())

    def at_zero_position(self, *args):
        try:
            machine_pos, relative_pos, dtg = STATUS.get_position()
            tolerance = 0.05 if self.units == 'in' else 1.0  # about 1 mm either way
            g54_active = STATUS.stat.g5x_index == 1
            at_zero = g54_active and abs(relative_pos[0]) <= tolerance and abs(relative_pos[1]) <= tolerance
        except Exception as e:
            if not getattr(self, '_g54Error', False):  # report once, not on every position update
                self._g54Error = True
                print('G54 zero label update failed:', e)
            return
        if at_zero:
            self.set_label(self.w.labelAtG54Zero, 'G54 X0 Y0', 'QLabel { background-color: white; color: black; }')
        else:
            self.set_label(self.w.labelAtG54Zero, 'G54 not at X0 Y0', 'QLabel { background-color: gray; color: white; }')

    def steel_gauge(self, thickness):
        return min(GAUGES, key=lambda gauge: abs(GAUGES[gauge] - thickness))

    def thickness_text(self, thickness):
        # inches: nearest 1/16 in. or steel gauge when within THICKNESS_TOLERANCE of one, otherwise decimal inches
        if thickness <= 0:
            return ''  # not set
        if self.units != 'in':
            return f'{thickness:g} mm'
        tol = self.THICKNESS_TOLERANCE
        sixteenths = round(thickness * 16)
        fraction_ok = thickness >= 1 / 16 and abs(sixteenths / 16 - thickness) <= tol
        gauge = self.steel_gauge(thickness)
        gauge_ok = abs(GAUGES[gauge] - thickness) <= tol
        if gauge_ok and (not fraction_ok or thickness < 0.1):  # thin sheet: prefer the gauge
            return f'{gauge} ga.'
        if fraction_ok:
            fraction = Fraction(sixteenths, 16)
            whole, remainder = divmod(fraction.numerator, fraction.denominator)
            if remainder == 0:
                value = str(whole)
            elif whole:
                value = f'{whole} {remainder}/{fraction.denominator}'
            else:
                value = f'{remainder}/{fraction.denominator}'
            return f'{value} in.'
        return f'{thickness:.3f} in.'

    def update_program_state_label(self):
        try:
            if hal.get_value('halui.program.is-idle'):
                color, text = '#ff0000', 'IDLE'
            elif hal.get_value('halui.program.is-paused'):
                color, text = '#ffff00', 'PAUSED'
            elif hal.get_value('halui.program.is-running'):
                color, text = '#00aa00', 'RUNNING'
            else:
                color, text = '#808080', 'UNKNOWN'
        except Exception as e:
            if not getattr(self, '_stateError', False):  # report once, not every 100 ms
                self._stateError = True
                print('Program state label update failed:', e)
            return
        self.set_label(self.w.programStateLabel, text, 'QLabel { background-color: %s; color: black; }' % color)

    def latest_file_dir(self):
        path = self.iniFile.find('FLAMECUT', 'LATEST_FILE_DIR') or self.iniFile.find('DISPLAY', 'PROGRAM_PREFIX')
        path = os.path.expanduser(path or '~/linuxcnc/nc_files')
        if not os.path.isabs(path):  # e.g. PROGRAM_PREFIX = ../../nc_files is relative to the config folder
            path = os.path.join(self.PATHS.CONFIGPATH, path)
        return os.path.normpath(path)

    def load_latest_button_clicked(self):
        directory = self.latest_file_dir()
        try:
            files = glob.glob(os.path.join(directory, '*.ngc'))
            if not files:
                raise FileNotFoundError(f'No .ngc files found in {directory}')
            latest = max(files, key=os.path.getmtime)
            self.overlayProgress.setValue(0)
            self.remove_temp_materials()
            ACTION.OPEN_PROGRAM(latest)
        except Exception as e:
            head = _translate('HandlerClass', 'File Error')
            msg = _translate('HandlerClass', 'Cannot open latest file')
            STATUS.emit('error', linuxcnc.OPERATOR_ERROR, f'{head}:\n{msg}:\n{e}\n')

    def update_cut_feed_rate_label(self):
        self.set_label(self.w.labelCutFeedRate, f'{self.w.cut_feed_rate.value():.1f}')


# required handler boiler code
def get_handlers(halcomp, widgets, paths):
    return [HandlerClass(halcomp, widgets, paths)]
