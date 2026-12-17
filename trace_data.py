"""Practice data of the AIOps & SRE internship, Level 2 (CareerByteCode). Plain Python 3, nothing to install.
The same online ordering service as Level 1, now split into 5 small services that call each other:
gateway -> orders -> (inventory, payments) and orders -> db. You get 1 hour of TRACES (every request, every hop, how long),
the change log and the alerts. ONE incident is hidden in it. Made from the set number: the same data every time."""
import json
import os
import random

SHOPS = ["Anna Bakery", "Kumar Mobiles", "Green Leaf Cafe", "Sri Textiles", "Book Nook", "Fresh Mart", "Spark Electricals",
         "Glow Salon", "Fit Zone", "Paws Pet Store", "Toy Planet", "Sweet Spot", "Print Hub", "Cycle World", "Herbal Care",
         "Pizza Corner", "Shoe Box", "Craft Studio", "Tech Fix", "Flower Bay"]
CITIES = ["Chennai", "Madurai", "Bengaluru", "Coimbatore", "Pune", "Hyderabad", "Kochi", "Mumbai", "Delhi", "Jaipur",
          "Lucknow", "Kolkata", "Ahmedabad", "Mysuru", "Trichy", "Chandigarh", "Indore", "Goa", "Vizag", "Puducherry"]
SERVICES = ["gateway", "orders", "inventory", "payments", "db"]
CAUSES = {"payments": "payments got slow (its bank partner)", "db": "the database locked up", "inventory": "a bad inventory deploy"}
BASE = {"gateway": 4, "orders": 6, "inventory": 12, "payments": 45, "db": 8}      # normal own time in ms


def shop(s):
    s = max(1, min(20, int(s))); r = random.Random(6100 + s)
    return {"set": s, "biz": SHOPS[s - 1], "city": CITIES[s - 1], "kind": "ordering service with 5 microservices",
            "cause": list(CAUSES)[(s - 1) % 3], "start": r.randint(20, 32), "length": r.randint(10, 16)}


def make(s, cause=None, start=None, length=None, seed=0):
    """(spans, changes, alerts) for one hour. cause = payments, db, inventory or none."""
    A = shop(s); cause = cause or A["cause"]; start = A["start"] if start is None else start; length = length or A["length"]
    r = random.Random(A["set"] * 1000 + seed * 7 + len(cause))
    spans, n = [], 0
    bad = lambda minute: cause != "none" and start <= minute < start + length

    def span(tid, parent, svc, t0, own, err=False, kids=()):
        nonlocal n
        n += 1; sid = f"s{n}"; t = t0 + own // 2; dur = own
        for k in kids:
            d = k(tid, sid, t); t += d; dur += d
        spans.append({"trace": tid, "span": sid, "parent": parent, "service": svc, "start_ms": t0, "ms": dur, "error": int(err)})
        return dur

    for i in range(3600):
        sec = i + r.random(); minute = int(sec // 60); tid = f"t{A['set']:02d}{i:05d}"; t0 = int(sec * 1000)
        jit = lambda svc: max(1, int(r.gauss(BASE[svc], BASE[svc] * 0.25)))
        slow_db = bad(minute) and cause == "db"; slow_pay = bad(minute) and cause == "payments"
        inv_err = bad(minute) and cause == "inventory" and r.random() < 0.22
        db = lambda tid, p, t: span(tid, p, "db", t, jit("db") * (14 if slow_db else 1))
        inv = lambda tid, p, t: span(tid, p, "inventory", t, jit("inventory") + (90 if inv_err else 0), inv_err, [db])
        pay = lambda tid, p, t: span(tid, p, "payments", t, jit("payments") * (9 if slow_pay else 1), slow_pay and r.random() < 0.05)
        checkout = r.random() < 0.4
        orders = lambda tid, p, t: span(tid, p, "orders", t, jit("orders"), inv_err, [db, inv] + ([pay] if checkout else []))
        span(tid, None, "gateway", t0, jit("gateway"), inv_err, [orders])
    changes = [{"minute": 8, "service": "gateway", "what": "config: new timeout 2 s"}, {"minute": 41 if start < 38 else 12, "service": "orders", "what": "deploy v3.4.1 (copy text)"}]
    if cause == "inventory":
        changes.append({"minute": start - 1, "service": "inventory", "what": "deploy v2.9.0 (new stock rules)"})
    else:
        changes.append({"minute": max(1, start - 9), "service": "inventory", "what": "deploy v2.8.7 (logging)"})
    if cause == "db":
        changes.append({"minute": start - 2, "service": "db", "what": "nightly report job started early"})
    changes.sort(key=lambda c: c["minute"])
    alerts = []
    for minute in range(60):
        if bad(minute):
            hit = {"payments": ["payments", "orders", "gateway"], "db": ["db", "orders", "inventory", "gateway"], "inventory": ["inventory", "orders", "gateway"]}[cause]
            for svc in hit:
                for _ in range(r.randint(0, 3)):                  # the same alert fires again and again (noise)
                    alerts.append({"minute": minute, "service": svc, "kind": "latency" if cause != "inventory" or svc != "inventory" else "errors"})
        if r.random() < 0.6:
            alerts.append({"minute": minute, "service": r.choice(SERVICES), "kind": "cpu"})          # noise that fires all day
    return spans, changes, alerts


def write(s, root="."):
    """Saves data/spans.json, data/changes.json and data/alerts.json once. Safe to call every day."""
    d = os.path.join(root, "data")
    if not os.path.exists(os.path.join(d, "spans.json")):
        os.makedirs(d, exist_ok=True)
        for name, rows in zip(("spans", "changes", "alerts"), make(s)):
            json.dump(rows, open(os.path.join(d, name + ".json"), "w", encoding="utf-8"), separators=(",", ":") if name == "spans" else (", ", ": "))
    return d
