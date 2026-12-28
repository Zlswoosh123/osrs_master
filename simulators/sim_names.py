"""Draws random names in the game's two fonts and checks that name_reader.py reads them.
    python3 sim_names.py"""
import sys,random,numpy as np; from setup_paths import REPO; sys.path.insert(0,REPO); import name_reader as n
random.seed(1); A='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
for f in('login','chat'):
    F=n.font(f); bad=0
    for _ in range(150):
        t=''.join(random.choice(A) for _ in range(random.randint(1,12))); 
        if len(t)>4 and random.random()<.4: t=t[:2]+' '+t[3:]
        m=np.hstack([np.pad(F[c],((0,0),(1,0))) if c!=' ' else np.zeros((15,4),bool) for c in t]); r=n.decode(m,F); t,r=t.replace('0','O'),(r[0].replace('0','O'),*r[1:])      # drawn alike
        if r[0]!=t: bad+=1; print(f,repr(t),r) if bad<6 else 0
    print(f,'bad',bad)
