p = "rail_alarm_core.py"; s = open(p, encoding="utf-8").read()
old = "    ap.add_argument('--no-show', action='store_true');"
new = "    ap.add_argument('--A', type=float); ap.add_argument('--T', type=float)   # (추가) 넓이 문턱, 흐름 문턱 바꾸기\n" + old
assert s.count(old) == 1; s = s.replace(old, new)
old = "    if a.no_show: CFG['SHOW'] = False\n"
new = old + "    if a.A is not None: CFG['A'] = a.A                 # (추가)\n    if a.T is not None: CFG['T'] = a.T                 # (추가)\n"
assert s.count(old) == 1; s = s.replace(old, new)
open(p, "w", encoding="utf-8").write(s)
