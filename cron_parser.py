#!/usr/bin/env python3
"""Cron expression parser and next-run calculator."""
import sys, time, datetime
def parse_field(field,mn,mx):
    values=set()
    for part in field.split(','):
        if part=='*': values.update(range(mn,mx+1))
        elif '/' in part:
            base,step=part.split('/'); step=int(step)
            start=mn if base=='*' else int(base)
            values.update(range(start,mx+1,step))
        elif '-' in part:
            a,b=part.split('-'); values.update(range(int(a),int(b)+1))
        else: values.add(int(part))
    return sorted(values)
def parse_cron(expr):
    parts=expr.split()
    return {'minute':parse_field(parts[0],0,59),'hour':parse_field(parts[1],0,23),
            'dom':parse_field(parts[2],1,31),'month':parse_field(parts[3],1,12),
            'dow':parse_field(parts[4],0,6)}
def next_run(cron,after=None):
    dt=after or datetime.datetime.now()
    dt=dt.replace(second=0,microsecond=0)+datetime.timedelta(minutes=1)
    for _ in range(525960):  # max 1 year
        if (dt.minute in cron['minute'] and dt.hour in cron['hour'] and
            dt.day in cron['dom'] and dt.month in cron['month'] and
            dt.weekday() in [d%7 for d in cron['dow']]): return dt
        dt+=datetime.timedelta(minutes=1)
    return None
expr=sys.argv[1] if len(sys.argv)>1 else '*/15 9-17 * * 1-5'
cron=parse_cron(expr)
print(f"Expression: {expr}")
for k,v in cron.items(): print(f"  {k}: {v[:10]}{'...' if len(v)>10 else ''}")
nr=next_run(cron); print(f"Next run: {nr}")
