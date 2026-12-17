"""The core of the slow service finder: OWN time per service (its time minus the time of the services it calls, your
Level 2 lesson), compared with a calm hour of the same service. The slowest one against its normal is where to look.
Plain Python, no web code here."""
import random
from collections import defaultdict

import trace_data as DD

from app.my_set import SET   # Day 1 writes app/my_set.py with your set number;      # your set number: the service the finder learns from
TITLE = "Where is it slow?"
FIELDS = {f"{s}_ms": {"type": "int", "min": 0, "max": 600000} for s in DD.SERVICES}
_M = {}            # what was learned, made once per run


def _p95(v):
    v = sorted(v)
    return v[int(0.95 * (len(v) - 1))] if v else 0


def own_times(spans):
    """(minute, service) -> own times: a span's ms minus the ms of its child spans."""
    kids = defaultdict(int)
    for s in spans:
        if s["parent"]:
            kids[(s["trace"], s["parent"])] += s["ms"]
    out = defaultdict(list)
    for s in spans:
        out[(s["start_ms"] // 60000, s["service"])].append(s["ms"] - kids[(s["trace"], s["span"])])
    return out


def model():
    """Normal = p95 own time per service in a calm hour. Minutes = the incident hour, minute by minute."""
    if _M:
        return _M
    calm = own_times(DD.make(SET, cause="none")[0]); hour = own_times(DD.make(SET)[0])
    normal = {s: _p95([v for (m, sv), vs in calm.items() if sv == s for v in vs]) for s in DD.SERVICES}
    minutes = {m: {f"{s}_ms": _p95(hour.get((m, s), [])) for s in DD.SERVICES} for m in range(60)}
    _M.update(normal=normal, minutes=minutes, A=DD.shop(SET))
    return _M


def predict(x):
    """x = each service's own p95 time this minute. Returns label, score (0-100) and the why."""
    m = model(); ratio = {s: x[f"{s}_ms"] / max(1, m["normal"][s]) for s in DD.SERVICES}
    slow = sorted((s for s in DD.SERVICES if ratio[s] >= 3), key=lambda s: -ratio[s])
    if not slow:
        return {"label": "all normal", "score": int(min(100, 10 * max(ratio.values()))), "why": ["every service is under 3x its calm time"]}
    why = [f"{s} {x[f'{s}_ms']} ms = {ratio[s]:.1f}x its calm {m['normal'][s]} ms" for s in slow[:2]]
    return {"label": f"look at {slow[0]}", "score": int(min(100, 10 * ratio[slow[0]])), "why": why}


def sample(s, k):
    """A real minute of set s's incident hour (every 3rd one from inside the incident)."""
    m = model(); A = m["A"]; r = random.Random(3700 + 17 * s + k)
    bad = list(range(A["start"], A["start"] + A["length"]))
    return dict(m["minutes"][r.choice(bad) if k % 3 == 2 else r.choice([i for i in range(60) if i not in bad])])


CASES = [   # 8 minutes a senior SRE checked
    ({"gateway_ms": 6, "orders_ms": 8, "inventory_ms": 16, "payments_ms": 60, "db_ms": 11}, "all normal"),
    ({"gateway_ms": 5, "orders_ms": 7, "inventory_ms": 15, "payments_ms": 55, "db_ms": 10}, "all normal"),
    ({"gateway_ms": 6, "orders_ms": 9, "inventory_ms": 17, "payments_ms": 62, "db_ms": 12}, "all normal"),
    ({"gateway_ms": 7, "orders_ms": 8, "inventory_ms": 18, "payments_ms": 58, "db_ms": 10}, "all normal"),
    ({"gateway_ms": 6, "orders_ms": 8, "inventory_ms": 16, "payments_ms": 420, "db_ms": 11}, "look at payments"),
    ({"gateway_ms": 6, "orders_ms": 8, "inventory_ms": 16, "payments_ms": 60, "db_ms": 150}, "look at db"),
    ({"gateway_ms": 6, "orders_ms": 8, "inventory_ms": 110, "payments_ms": 60, "db_ms": 11}, "look at inventory"),
    ({"gateway_ms": 7, "orders_ms": 12, "inventory_ms": 17, "payments_ms": 61, "db_ms": 140}, "look at db"),
]
