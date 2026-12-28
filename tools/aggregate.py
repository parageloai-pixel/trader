"""성적표(거장00) 실행 결과 합산.  python3 tools/aggregate.py results/scorecard_kr10.json"""
import json, sys
D = json.load(open(sys.argv[1]))
def dec(x):
    x = round(x); return x // 10**11, x // 10**8 % 1000, x // 10**4 % 10**4, x % 10**4
for run, rows in D.items():
    print(f"\n[{run}] {len(rows)}종목\n기법  거래  승률%    PF  평균%  흑자종목")
    for t in range(16):
        q = [dec(v[t]) for v in rows.values()]
        n, w, g, l = (sum(c) for c in zip(*q))
        act = [c for c in q if c[0]]
        print(f"{t+1:02d} {n:6d} {100*w/max(n,1):6.1f} {g/l if l else 99:6.2f} {(g-l)/max(n,1):6.2f}  {sum(c[2]>c[3] for c in act)}/{len(act)}")
    print("13번 최대 평가손%:", {k[4:]: round(v[16]) for k, v in rows.items()})
