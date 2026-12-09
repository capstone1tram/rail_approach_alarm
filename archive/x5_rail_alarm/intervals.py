import csv, sys
r = list(csv.DictReader(open(sys.argv[1]))); prev = False; start = last = None
print('판정', len(r), '경보', sum(x['alarm'] == '1' for x in r), '확정', sum(x['confirmed'] == '1' for x in r), '구간', r[0]['t'], '~', r[-1]['t'])
for x in r + [{'t': '-', 'confirmed': '0'}]:
    c = x['confirmed'] == '1'
    if c and not prev: start = x['t']
    if prev and not c: print('  확정 경보', start, '~', last)
    prev = c; last = x['t']
