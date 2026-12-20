"""Compare completed serial and MPI measurements from benchmark.sh."""
import argparse
import csv
import math
import re
from pathlib import Path


def result(folder):
    log = (folder/'solve.log').read_text()
    if not re.search(r'^End\s*$',log,re.M):
        raise ValueError(f'Incomplete run: {folder}')
    steps = re.findall(r'^Time = (\d+)s?\s*$',log,re.M)
    clocks = list(map(float,re.findall(r'ClockTime = ([\d.]+) s',log)))
    if list(map(int,steps)) != list(range(1,13)) or len(clocks)!=12:
        raise ValueError(f'Expected twelve iterations: {folder}')
    summary = (folder/'summary').read_text()
    phases = {label:(float(seconds),float(mib)) for label,seconds,mib in
              re.findall(r'(split|solve) wall=([\d.]+)s peakRSS=([\d.]+)MiB',summary)}
    wall,rss = phases['solve']
    n = int(folder.name[2:])
    split,split_rss = phases['split'] if n>1 else (0,0)
    if rss<=0 or (n>1 and split_rss<=0):
        raise ValueError(f'Missing RSS: {folder}')
    for field, count in [('U',54),('p',18)]:
        readings = (folder/'postProcessing/seats/0'/field).read_text().splitlines()
        final = readings[-1].replace('(',' ').replace(')',' ').split()
        if (float(final[0])!=10 or len(final)!=count+1 or
                not all(math.isfinite(float(x)) and abs(float(x))<1e25 for x in final[1:])):
            raise ValueError(f'Invalid {field} probes: {folder}')
    pressure = re.findall(r'Solving for p, .*No Iterations (\d+)',log)
    return dict(ranks=n, split_s=split, solver_s=wall, total_s=round(split+wall,3),
                warmup_s=clocks[1], step_s=round((clocks[-1]-clocks[1])/10,3),
                solve_MiB=rss, split_MiB=split_rss, p_iterations=sum(map(int,pressure[2:])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path',type=Path)
    args = parser.parse_args()
    rows = [result(args.path/f'np{n}') for n in (1,2,4,8)]
    for row in rows:
        speedup = rows[0]['step_s']/row['step_s']
        row.update(speedup=round(speedup,3),efficiency_pct=round(100*speedup/row['ranks'],1))
        print(row)
    with (args.path/'summary.csv').open('w',newline='') as f:
        writer = csv.DictWriter(f,fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__=='__main__':
    main()
