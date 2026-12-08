#!/usr/bin/env python3
"""Compares the logged auto volts samples with each material's set voltage.
usage: volts_log_summary.py [volts_guard_log.csv]      (default: ./volts_guard_log.csv)"""
import csv, sys
from collections import OrderedDict

path = sys.argv[1] if len(sys.argv) > 1 else 'volts_guard_log.csv'
groups = OrderedDict()
with open(path, newline='') as f:
    for r in csv.DictReader(f):
        try:
            key = (r['material'], r['name'])
            groups.setdefault(key, []).append((float(r['set_volts']), float(r['auto_target']), r['result']))
        except (KeyError, ValueError):
            continue
if not groups:
    sys.exit('no samples in ' + path)
print(f"{'material':>8}  {'name':<22}{'n':>4}{'set V':>8}{'avg tgt':>9}{'min':>7}{'max':>7}{'avg diff':>9}{'avg %':>7}{'stops':>6}")
for (mat, name), rows in groups.items():
    tg = [t for _, t, _ in rows]
    setv = rows[-1][0]  # the set voltage at the most recent sample
    avg = sum(tg) / len(tg)
    stops = sum(1 for _, _, res in rows if res == 'STOP')
    print(f"{mat:>8}  {name[:21]:<22}{len(rows):>4}{setv:>8.1f}{avg:>9.1f}{min(tg):>7.1f}{max(tg):>7.1f}"
          f"{avg - setv:>+9.1f}{(avg - setv) * 100 / setv:>+7.1f}{stops:>6}")
print("\navg diff / avg %: positive means the auto volts target runs above the material's set voltage.")
