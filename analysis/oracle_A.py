"""Independent throwaway oracle for Tool A (NOT application code). Implements the Phase 2 decisions to produce golden values for tests."""
import csv,datetime as dt,collections,re
D='data/toolA_coaching/'
ASOF=dt.date(2026,12,10)
R=lambda f:list(csv.DictReader(open(D+f,newline='')))
def pdate(s):
    s=s.strip()
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}',s): return dt.date.fromisoformat(s)
    if re.fullmatch(r'\d{2}/\d{2}/\d{4}',s): return dt.datetime.strptime(s,'%d/%m/%Y').date()
    return None
seen=set();co=[]
for r in R('coachees.csv'):
    k=tuple(r.values())
    if k in seen: continue
    seen.add(k);co.append(r)
C={r['coachee_id']:r for r in co}
coaches={r['coach_id']:r for r in R('coaches.csv')}
goals=[g for g in R('goals.csv') if g['coachee_id'] in C]
G={g['goal_id']:g for g in goals}
ses=[]
for s in R('sessions.csv'):
    d=pdate(s['session_date']); s['d']=d
    if s['goal_id'] not in G or G[s['goal_id']]['coachee_id']!=s['coachee_id']: continue
    if d is None or d>ASOF: continue
    c=C[s['coachee_id']]
    if d<pdate(c['engagement_start']) : continue
    ses.append(s)
print('sessions kept',len(ses),'of 245')
def valid(s): return s['gas_rating'].strip() in ('-2','-1','0','1','2')
latest={};hist=collections.defaultdict(list)
for s in sorted(ses,key=lambda s:(s['d'],s['session_id'])):
    if valid(s): latest[s['goal_id']]=int(s['gas_rating']);hist[s['goal_id']].append(int(s['gas_rating']))
print('G025 latest (S0125 excluded):',latest['G025'],hist['G025'],' G005:',hist['G005'],'G012:',hist['G012'])
by=collections.defaultdict(list)
for g,v in latest.items(): by[G[g]['coachee_id']].append(v)
gas={c:sum(v) for c,v in by.items()}
print('coachees with GAS',len(by),'; >=0:',sum(1 for c,v in by.items() if sum(v)>=0),'; <0:',[c for c,v in by.items() if sum(v)<0])
means={c:sum(v)/len(v) for c,v in by.items()}
print('mean of coachee GAS',round(sum(means.values())/len(means),4))
print('per coachee GAS',{c:round(m,2) for c,m in sorted(means.items())})
print('goal latest distribution',collections.Counter(latest.values()))
# flags
last={}
for s in ses: last[s['coachee_id']]=max(last.get(s['coachee_id'],dt.date.min),s['d'])
print('days since last session >28:',{c:(ASOF-d).days for c,d in last.items() if (ASOF-d).days>28})
print('days since last session top5',sorted(((ASOF-d).days,c) for c,d in last.items())[-5:])
flat=[g for g,h in hist.items() if len(h)>=3 and len(set(h[-3:]))==1]
print('flat last 3 valid ratings goals:',[(g,G[g]['coachee_id'],hist[g]) for g in flat])
kept=collections.defaultdict(lambda:[0,0])
for s in ses:
    k,m=int(s['commitments_kept']),int(s['commitments_made'])
    if k>m: continue
    kept[s['coachee_id']][0]+=k;kept[s['coachee_id']][1]+=m
low={c:(k,m,round(k/m,3)) for c,(k,m) in kept.items() if k/m<0.5}
print('<50% kept:',low)
print('lowest kept rates',sorted((round(k/m,2),c) for c,(k,m) in kept.items())[:4])
def yes(s): return s['escalation_flag'].strip().lower() in('y','yes')
print('escalated coachees:',sorted({s['coachee_id'] for s in ses if yes(s)}),[(s['session_id'],s['coachee_id'],C[s['coachee_id']]['coach_id']) for s in ses if yes(s)])
load=collections.Counter(c['coach_id'] for c in co if dt.date.fromisoformat(c['engagement_start'])<=ASOF<=dt.date.fromisoformat(c['engagement_end']))
print('caseload',dict(load),'max',{k:v['max_active_coachees'] for k,v in coaches.items()},'over:',[k for k,v in load.items() if k in coaches and v>int(coaches[k]['max_active_coachees'])])
print('track counts (deduped)',collections.Counter(c['nationalisation_track'] for c in co))
print('sponsor pairs',sorted(collections.Counter((c['bank'],c['sponsor_role']) for c in co).items()))
print('goals kept',len(goals),'(50 minus orphan G050)')
print('coachees by role_type',collections.Counter(c['role_type'] for c in co))
for rt in ('Finance','Non-finance'):
    ids=[c for c in by if C[c]['role_type']==rt]; print(rt,len(ids),'>=0:',sum(1 for c in ids if sum(by[c])>=0),'mean',round(sum(means[c] for c in ids)/len(ids),3))
# S0161 / CE15 check effect
print('CE15 sessions kept',sum(1 for s in ses if s['coachee_id']=='CE15'),'(of 15 raw)')
