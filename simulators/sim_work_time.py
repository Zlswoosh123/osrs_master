"""What counts as working and what as idle: session log -> run_report -> dashboard, for a live run
and for runs filled in from old logs. Needs no game and no port.
    python3 sim_work_time.py"""
import os, shutil, sys, time
from setup_paths import REPO, TEMP
T = TEMP + '/work_time'
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T + '/logs')
for f in ('dashboard.py', 'dashboard.html', 'run_report.py', 'blackout.py'):
    shutil.copy(f'{REPO}/{f}', T)
os.chdir(T); sys.path.insert(0, T)
import dashboard as d, run_report as r

def secs(stretches):
    out = {}
    for state, a, b in stretches:
        out[state] = round(out.get(state, 0) + b - a, 1)
    ends = [x[1:] for x in stretches]
    assert all(a[1] == b[0] for a, b in zip(ends, ends[1:])), stretches      # no gaps, no overlap
    return out

# [seconds into the run, event, value]
EVENTS = [(100, 'distracted', 10), (200, 'afk', 40), (300, 'short_break', 60),
          (400, 'short_break', 100), (505, 'batch_ran', 30),              # 30 of those 100 s still working
          (600, 'long_break_start', ''), (900, 'long_break', 300), (901, 'batch_ran', 50),
          (1000, 'long_break_start', ''), (1010, 'logout', ''), (1300, 'login', ''), (1310, 'long_break', 310),
          (1400, 'pause', ''), (1450, 'resume', 50), (2000, 'stop', '')]
t = r.Timeline(0)
for at, event, value in EVENTS:
    t.event(event, value, at)
want = {'break': 10 + 40 + 60 + 70 + 250 + 10, 'offline': 290, 'paused': 50}
want['playing'] = 2000 - sum(want.values())
assert secs(t.stretches(2000)) == want, (secs(t.stretches(2000)), want)
t = r.Timeline(0); t.event('distracted', 10, 100)
assert t.stretches(105)[-1] == ['break', 100, 105]                       # right in the middle of one

# a run reported by the old code (pauses as playing), then `import` of its log
d.create_tables()
start = int(time.time()) - 86400
stamp = time.strftime('%Y-%m-%d_%H%M%S', time.localtime(start))
with open(f'logs/AIO_Crafting_{stamp}.csv', 'w') as f:
    f.write('time,elapsed_min,script,trip,event,value,detail\n')
    for at, event, value in EVENTS:
        f.write(f"x,{at / 60:.2f},AIO_Crafting,1,{event},{value},{'run time reached' if event == 'stop' else ''}\n")
old = r.Timeline(start)
for at, event, value in EVENTS:
    if event not in ('distracted', 'afk', 'batch_ran'):
        old.event(event, value, start + at)
run = dict(id=f'VM1/AIO_Crafting_{stamp}', vm='VM1', script='AIO_Crafting', preset='', account='someone', trips=3,
           started=start, ended=start + 2000, as_of=start + 2000, reason='run time reached', stretches=old.stretches(start + 2000))
d.save_run(run, time.time())
def stored():
    with d.database() as db:
        return secs([tuple(x) for x in db.execute('SELECT state, start, end FROM stretches ORDER BY start')])
before = stored()
from_log = r.old_run(f'logs/AIO_Crafting_{stamp}.csv', 'VM1', [])
for _ in range(2):                                                        # twice: the same result
    d.save_run(from_log, time.time())
    after = stored()
    assert abs(after['break'] - before['break'] - 50) < 4 and sum(after.values()) == 2000, (before, after)
    assert after['offline'] == before['offline'] and after['paused'] == before['paused']
with d.database() as db:
    h = d.hours_by_account(db, start + 1000, start + 1400)['someone']
assert abs(sum(h.values()) * 3600 - 400) < .1 and abs(h['offline'] * 3600 - 290) < 1, h
print('before the import', before, '\nafter', after, '\nall good')
