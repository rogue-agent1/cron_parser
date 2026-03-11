#!/usr/bin/env python3
"""Cron expression parser — parse, validate, and compute next run times.

Supports standard 5-field cron: minute hour dom month dow
With extensions: ranges (1-5), steps (*/15), lists (1,3,5), names (MON-FRI).

Usage:
    python cron_parser.py "*/15 * * * *"
    python cron_parser.py "0 9 * * MON-FRI" --next 5
    python cron_parser.py --test
"""

import sys
from datetime import datetime, timedelta

DOW_MAP = {'SUN':0,'MON':1,'TUE':2,'WED':3,'THU':4,'FRI':5,'SAT':6}
MON_MAP = {'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,
           'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}
FIELD_RANGES = [(0,59),(0,23),(1,31),(1,12),(0,6)]
FIELD_NAMES = ['minute','hour','dom','month','dow']


def _expand_field(field: str, lo: int, hi: int, name_map: dict = None) -> set:
    """Expand a single cron field into a set of values."""
    values = set()
    for part in field.split(','):
        part = part.strip().upper()
        # Substitute names
        if name_map:
            for k, v in name_map.items():
                part = part.replace(k, str(v))

        if '/' in part:
            base, step = part.split('/')
            step = int(step)
            if base == '*':
                start = lo
            elif '-' in base:
                start = int(base.split('-')[0])
            else:
                start = int(base)
            for v in range(start, hi + 1, step):
                values.add(v)
        elif part == '*':
            values.update(range(lo, hi + 1))
        elif '-' in part:
            a, b = part.split('-')
            values.update(range(int(a), int(b) + 1))
        else:
            values.add(int(part))

    # Validate range
    for v in values:
        if v < lo or v > hi:
            raise ValueError(f"Value {v} out of range [{lo},{hi}]")
    return values


class CronExpr:
    def __init__(self, expr: str):
        self.raw = expr.strip()
        parts = self.raw.split()
        if len(parts) != 5:
            raise ValueError(f"Expected 5 fields, got {len(parts)}: {self.raw}")

        maps = [None, None, None, MON_MAP, DOW_MAP]
        self.fields = []
        for i, (part, (lo, hi)) in enumerate(zip(parts, FIELD_RANGES)):
            self.fields.append(_expand_field(part, lo, hi, maps[i]))

    @property
    def minutes(self): return self.fields[0]
    @property
    def hours(self): return self.fields[1]
    @property
    def doms(self): return self.fields[2]
    @property
    def months(self): return self.fields[3]
    @property
    def dows(self): return self.fields[4]

    def matches(self, dt: datetime) -> bool:
        """Check if datetime matches this cron expression."""
        return (dt.minute in self.minutes and
                dt.hour in self.hours and
                dt.day in self.doms and
                dt.month in self.months and
                dt.weekday() + 1 % 7 in self.dows)  # Python: Mon=0, Cron: Sun=0

    def next_run(self, after: datetime = None, count: int = 1) -> list:
        """Find next matching datetime(s) after given time."""
        if after is None:
            after = datetime.now()
        # Start from next minute
        dt = after.replace(second=0, microsecond=0) + timedelta(minutes=1)
        results = []
        max_iter = 366 * 24 * 60  # 1 year of minutes

        for _ in range(max_iter):
            if (dt.minute in self.minutes and
                dt.hour in self.hours and
                dt.month in self.months and
                dt.day in self.doms and
                dt.isoweekday() % 7 in self.dows):
                results.append(dt)
                if len(results) >= count:
                    return results
            dt += timedelta(minutes=1)

        return results

    def describe(self) -> str:
        """Human-readable description."""
        parts = []
        if self.minutes == set(range(0, 60)):
            parts.append("every minute")
        elif len(self.minutes) == 1:
            parts.append(f"at minute {min(self.minutes)}")
        else:
            parts.append(f"at minutes {','.join(map(str, sorted(self.minutes)))}")

        if self.hours != set(range(0, 24)):
            parts.append(f"hour {','.join(map(str, sorted(self.hours)))}")

        if self.doms != set(range(1, 32)):
            parts.append(f"on day {','.join(map(str, sorted(self.doms)))}")

        dow_names = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat']
        if self.dows != set(range(0, 7)):
            parts.append(f"on {','.join(dow_names[d] for d in sorted(self.dows))}")

        return ' '.join(parts)


def test():
    print("=== Cron Parser Tests ===\n")

    # Every 15 minutes
    c = CronExpr("*/15 * * * *")
    assert c.minutes == {0, 15, 30, 45}
    print(f"✓ */15: minutes = {sorted(c.minutes)}")

    # 9 AM weekdays
    c2 = CronExpr("0 9 * * MON-FRI")
    assert c2.minutes == {0}
    assert c2.hours == {9}
    assert c2.dows == {1, 2, 3, 4, 5}
    print(f"✓ Weekday 9AM: dow = {sorted(c2.dows)}")

    # Next runs
    base = datetime(2026, 3, 11, 6, 30, 0)
    runs = CronExpr("0 * * * *").next_run(after=base, count=3)
    assert len(runs) == 3
    assert runs[0] == datetime(2026, 3, 11, 7, 0)
    print(f"✓ Next 3 hourly runs from {base}: {[str(r) for r in runs]}")

    # Specific time
    c3 = CronExpr("30 2 1 * *")
    assert c3.minutes == {30}
    assert c3.hours == {2}
    assert c3.doms == {1}
    print(f"✓ Monthly: {c3.describe()}")

    # Lists
    c4 = CronExpr("0 8,12,18 * * *")
    assert c4.hours == {8, 12, 18}
    print(f"✓ Lists: hours = {sorted(c4.hours)}")

    # Ranges
    c5 = CronExpr("0 9-17 * * *")
    assert c5.hours == set(range(9, 18))
    print(f"✓ Range: hours = {sorted(c5.hours)}")

    # Invalid
    for bad in ["* * *", "60 * * * *", "* 25 * * *"]:
        try:
            CronExpr(bad)
            assert False, f"Should reject: {bad}"
        except ValueError:
            pass
    print("✓ Invalid expressions rejected")

    # Description
    desc = CronExpr("*/15 * * * *").describe()
    assert "minute" in desc
    print(f"✓ Describe: {desc}")

    print("\nAll tests passed! ✓")


def main():
    args = sys.argv[1:]
    if not args or args[0] == "--test":
        test()
    else:
        expr = args[0]
        c = CronExpr(expr)
        count = 5
        if "--next" in args:
            count = int(args[args.index("--next") + 1])
        print(f"Expression: {expr}")
        print(f"Description: {c.describe()}")
        print(f"\nNext {count} runs:")
        for dt in c.next_run(count=count):
            print(f"  {dt}")


if __name__ == "__main__":
    main()
