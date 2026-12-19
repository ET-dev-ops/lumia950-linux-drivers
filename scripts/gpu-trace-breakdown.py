import re, sys, collections
LINE = re.compile(r'^\s*(.+?)-(\d+)\s+\[(\d+)\]\s+\S+\s+([\d.]+):\s+(\w+):\s*(.*)$')
def analyse(path):
    q, r, d, comm_of_ctx, job_bos = {}, {}, {}, {}, {}
    last_submit = {}
    freq = []
    for ln in open(path, encoding='utf-8', errors='replace'):
        if ln.startswith('#'): continue
        m = LINE.match(ln)
        if not m: continue
        task, pid, cpu, ts, ev, rest = m.groups(); ts = float(ts); comm = task.split(':')[0]
        if ev == 'msm_gpu_submit':
            b = re.search(r'bos=(\d+) cmds=(\d+)', rest); last_submit[pid] = (int(b.group(1)), int(b.group(2)))
        elif ev.startswith('drm_sched_job_'):
            f = re.search(r'fence=(\d+):(\d+)', rest)
            if not f: continue
            key = (int(f.group(1)), int(f.group(2)))
            if ev == 'drm_sched_job_queue':
                q[key] = ts; comm_of_ctx.setdefault(key[0], comm)
                if pid in last_submit: job_bos[key] = last_submit.pop(pid)
            elif ev == 'drm_sched_job_run': r[key] = ts
            elif ev == 'drm_sched_job_done': d[key] = ts
        elif ev == 'msm_gpu_freq_change':
            freq.append((ts, int(rest.split('=')[1])))
    jobs = sorted((d[k], k) for k in d if k in r)
    prev = 0; per = collections.defaultdict(list)
    for dt, k in jobs:
        st = max(r[k], prev); inc = max(0.0, dt - st); prev = dt
        per[(comm_of_ctx.get(k[0], '?'), job_bos.get(k, (None, None)))].append(inc * 1000)
    t0, t1 = min(q.values()), max(d.values())
    # time-weighted clock from the freq events (MHz); before the first event assume the first value
    acc = 0; last_t, last_f = t0, (freq[0][1] if freq else 0)
    for t, f in freq:
        if t > last_t: acc += last_f * (t - last_t); last_t = t
        last_f = f
    acc += last_f * (t1 - last_t)
    print(f'  GPU clock time-weighted {acc / (t1 - t0):.0f} MHz over {t1 - t0:.2f} s')
    for (c, bc), v in sorted(per.items(), key=lambda x: -sum(x[1])):
        if len(v) < 20: continue
        v.sort(); n = len(v)
        print(f'  {c:9s} bos/cmds {str(bc):10s} jobs {n:5d} ({n / (t1 - t0):5.1f}/s)  GPU ms per job mean {sum(v) / n:5.2f}  median {v[n // 2]:5.2f}  p90 {v[int(n * .9)]:5.2f}  total {sum(v):7.1f} ms')
for p in sys.argv[1:]:
    print(p.split('/')[-1]); analyse(p)
