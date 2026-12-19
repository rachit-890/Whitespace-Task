import csv, datetime as dt, collections
D = "data/toolA_coaching/"
ASOF = dt.date(2026, 12, 10)

def pdate(s):
    for f in ("%Y-%m-%d", "%d/%m/%Y"):
        try: return dt.datetime.strptime(s, f).date()
        except ValueError: pass

rows = list(csv.reader(open(D + "sessions.csv", newline="")))[1:]
goals = {r[0]: r for r in list(csv.reader(open(D + "goals.csv", newline="")))[1:]}
coachees = {}
for r in list(csv.reader(open(D + "coachees.csv", newline="")))[1:]:
    coachees[r[0]] = r  # dedupes CE07

valid = collections.defaultdict(list)
commit = collections.defaultdict(lambda: [0, 0])
for r in rows:
    sid, gid, cid, ds, rt, made, kept = r[0], r[1], r[2], r[3], r[4], r[5], r[6]
    d = pdate(ds)
    if d is None or d > ASOF: continue
    start = pdate(coachees[cid][10]) if cid in coachees else None
    if start and d < start: continue
    if int(kept) <= int(made):
        commit[cid][0] += int(kept); commit[cid][1] += int(made)
    if rt.strip() in {"-2", "-1", "0", "1", "2"}:
        valid[gid].append((d, int(rt), sid))

latest = collections.defaultdict(list)
for gid, v in valid.items():
    v.sort()
    if gid not in goals or goals[gid][1] not in coachees: continue
    latest[goals[gid][1]].append(v[-1][1])
    if len(v) >= 3 and len({x[1] for x in v[-3:]}) == 1:
        print("SAME LAST 3:", gid, goals[gid][1], [x[1] for x in v[-3:]])
gas = {c: sum(v) / len(v) for c, v in latest.items()}
print("coachees with GAS:", len(gas))
print("mean GAS: %.2f" % (sum(gas.values()) / len(gas)))
print("share >= 0:", sum(g >= 0 for g in gas.values()), "/", len(gas))
print("CE09 commitments:", commit["CE09"])
print("G025 valid:", [(str(d), r, s) for d, r, s in valid["G025"]])
print("S0161 kept:", [s for v in valid.values() for d, r, s in v if s == "S0161"])
