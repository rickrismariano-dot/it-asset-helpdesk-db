"""Build the IT asset and help desk database with made-up sample data.

Usage: python src/build_db.py [path/to/it_ops.db]
The same seed always gives the same data, so reports and tests are repeatable.
"""
from __future__ import annotations

import random
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT_DATE = date(2026, 12, 15)

FIRST = ["Ana", "Ben", "Carla", "Dan", "Ella", "Franco", "Gia", "Hector", "Ivy", "Jun", "Kat", "Leo", "Mara", "Nico",
         "Olive", "Paolo", "Queenie", "Rafa", "Sam", "Tess", "Ula", "Vince", "Wena", "Xian", "Yna", "Zed"]
LAST = ["Abad", "Bautista", "Cruz", "Dizon", "Estrada", "Flores", "Garcia", "Herrera", "Ilagan", "Javier", "Lim",
        "Mendoza", "Navarro", "Ocampo", "Pascual", "Quintos", "Reyes", "Santos", "Torres", "Uy", "Villanueva", "Yap"]
DEPARTMENTS = ["Finance", "HR", "Operations", "Sales", "Engineering", "IT"]
VENDORS = ["Northwind Devices", "Contoso Hardware", "Fabrikam Networks", "Tailspin Imaging", "Litware Supply"]
MODELS = {
    "Laptop": [("ProBook 450", 52000), ("Latitude 5440", 61000), ("ThinkPad E14", 48000)],
    "Desktop": [("OptiPlex 7010", 42000), ("ThinkCentre M70", 39000)],
    "Monitor": [("24in IPS", 8500), ("27in QHD", 14500)],
    "Phone": [("Desk IP Phone", 6200)],
    "Printer": [("LaserJet M404", 18000)],
    "Network": [("24-port PoE Switch", 38000), ("Wi-Fi 6 AP", 9500)],
    "Camera": [("4MP Dome", 7800), ("4MP Bullet", 8200)],
}
LICENSES = [("Microsoft 365 E3", 110, 1900.0), ("Adobe Acrobat Pro", 40, 1050.0), ("AutoCAD LT", 12, 2600.0),
            ("Power BI Pro", 30, 560.0), ("Zoom Pro", 25, 820.0), ("Antivirus Suite", 140, 150.0),
            ("Project Plan 3", 15, 1700.0), ("Visio Plan 2", 10, 870.0)]
SLA = [("P1", 0.5, 4), ("P2", 1, 8), ("P3", 4, 24), ("P4", 8, 72)]
SUBJECTS = {
    "Hardware": ["Laptop will not boot", "Battery drains fast", "Keyboard keys stuck", "Screen flickers"],
    "Software": ["App crashes on start", "Need software installed", "Excel add-in missing", "Update failed"],
    "Network": ["Wi-Fi drops in meeting room", "VPN will not connect", "Slow shared drive"],
    "Access": ["Password reset", "Need folder access", "MFA phone changed", "New hire account"],
    "Email": ["Mailbox full", "Shared mailbox access", "Emails going to junk"],
    "Printer": ["Printer offline", "Paper jam error", "Scan to email not working"],
    "CCTV": ["Camera offline on NVR", "Need footage export", "Camera view blurry"],
}
# Some categories are slower to fix, which gives the SLA report a story.
SLOWNESS = {"Hardware": 1.1, "Software": 0.7, "Network": 1.6, "Access": 0.4, "Email": 0.5, "Printer": 0.9, "CCTV": 1.4}


def iso(dt: datetime | date) -> str:
    return dt.isoformat(sep=" ") if isinstance(dt, datetime) else dt.isoformat()


def build(db_path: Path, seed: int = 42) -> Path:
    rng = random.Random(seed)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((ROOT / "sql" / "schema.sql").read_text())
    con.executescript((ROOT / "sql" / "views.sql").read_text())
    con.execute("INSERT INTO report_settings VALUES (1, ?)", (iso(REPORT_DATE),))

    con.executemany("INSERT INTO departments(name) VALUES (?)", [(d,) for d in DEPARTMENTS])
    con.executemany("INSERT INTO vendors(name) VALUES (?)", [(v,) for v in VENDORS])
    con.executemany("INSERT INTO sla_policies VALUES (?,?,?)", SLA)

    # Employees: 5 IT agents plus 115 staff, 10 of whom have left.
    used = set()
    employees = []
    for i in range(120):
        while True:
            name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
            if name not in used:
                used.add(name)
                break
        dept = 6 if i < 5 else rng.randint(1, 5)
        hired = date(2019, 1, 1) + timedelta(days=rng.randint(0, 2300))
        left = None
        if 5 <= i < 15:
            left = REPORT_DATE - timedelta(days=rng.randint(5, 150))
            hired = min(hired, left - timedelta(days=200))
        email = name.lower().replace(" ", ".") + "@example.com"
        employees.append((name, email, dept, 1 if i < 5 else 0, iso(hired), iso(left) if left else None))
    con.executemany("INSERT INTO employees(full_name,email,department_id,is_it_agent,hired_on,left_on) VALUES (?,?,?,?,?,?)", employees)
    staff_ids = list(range(6, 121))
    active_staff = [i for i in staff_ids if employees[i - 1][5] is None]
    left_staff = [i for i in staff_ids if employees[i - 1][5] is not None]

    # Assets
    assets = []
    counts = {"Laptop": 125, "Desktop": 30, "Monitor": 70, "Phone": 25, "Printer": 8, "Network": 14, "Camera": 24}
    n = 0
    for atype, qty in counts.items():
        for _ in range(qty):
            n += 1
            model, cost = rng.choice(MODELS[atype])
            bought = date(2022, 1, 1) + timedelta(days=rng.randint(0, 1400))
            warranty_years = 3 if atype in ("Laptop", "Desktop") else 2
            assets.append((f"GA-{atype[:3].upper()}-{n:04d}", atype, model, f"SN{rng.randint(10**8, 10**9 - 1)}",
                           rng.randint(1, len(VENDORS)), iso(bought), round(cost * rng.uniform(0.95, 1.08), 2),
                           iso(bought.replace(year=bought.year + warranty_years) if not (bought.month == 2 and bought.day == 29) else bought + timedelta(days=365 * warranty_years))))
    con.executemany("INSERT INTO assets(asset_tag,asset_type,model,serial_no,vendor_id,purchased_on,cost_php,warranty_end) VALUES (?,?,?,?,?,?,?,?)", assets)

    # Retire a few old ones, send a few to repair.
    con.execute("UPDATE assets SET status='Retired' WHERE asset_id IN (SELECT asset_id FROM assets WHERE asset_type='Laptop' ORDER BY purchased_on LIMIT 6)")

    # Assignments: each active staff member gets a laptop (most) and maybe a monitor/phone.
    laptops = [r[0] for r in con.execute("SELECT asset_id FROM assets WHERE asset_type IN ('Laptop','Desktop') AND status <> 'Retired' ORDER BY asset_id")]
    monitors = [r[0] for r in con.execute("SELECT asset_id FROM assets WHERE asset_type IN ('Monitor','Phone') ORDER BY asset_id")]
    rng.shuffle(laptops)
    rng.shuffle(monitors)
    holders = active_staff + left_staff
    for emp in holders:
        hired = date.fromisoformat(employees[emp - 1][4])
        start = max(hired, date(2022, 6, 1)) + timedelta(days=rng.randint(0, 30))
        if laptops:
            con.execute("INSERT INTO asset_assignments(asset_id,employee_id,assigned_on) VALUES (?,?,?)", (laptops.pop(), emp, iso(start)))
        if monitors and rng.random() < 0.7:
            con.execute("INSERT INTO asset_assignments(asset_id,employee_id,assigned_on) VALUES (?,?,?)", (monitors.pop(), emp, iso(start)))
    # Most leavers returned their kit; 4 did not (offboarding gaps).
    for emp in left_staff[4:]:
        left_on = employees[emp - 1][5]
        con.execute("UPDATE asset_assignments SET returned_on=? WHERE employee_id=? AND returned_on IS NULL", (left_on, emp))
    con.execute("UPDATE assets SET status='Repair' WHERE asset_id IN (SELECT asset_id FROM assets WHERE status='In stock' AND asset_type='Laptop' LIMIT 3)")

    # Licenses
    con.executemany("INSERT INTO software_licenses(product,seats_owned,cost_per_seat,renews_on) VALUES (?,?,?,?)",
                    [(p, s, c, iso(date(2027, rng.randint(1, 12), 1))) for p, s, c in LICENSES])
    wanted = {1: 1.0, 2: 0.3, 3: 0.12, 4: 0.3, 5: 0.15, 6: 1.0, 7: 0.06, 8: 0.05}
    for lic, share in wanted.items():
        for emp in holders:
            if rng.random() < share:
                con.execute("INSERT INTO license_assignments VALUES (?,?,?)", (lic, emp, employees[emp - 1][4]))
    # Over-allocate AutoCAD LT on purpose: 3 extra people.
    have = {r[0] for r in con.execute("SELECT employee_id FROM license_assignments WHERE license_id=3")}
    extra = [e for e in active_staff if e not in have][:max(0, 15 - len(have))]
    con.executemany("INSERT INTO license_assignments VALUES (3,?,?)", [(e, "2026-11-01") for e in extra])
    # Leavers' licenses: the ones who returned devices also lost licenses.
    for emp in left_staff[4:]:
        con.execute("DELETE FROM license_assignments WHERE employee_id=?", (emp,))

    # Tickets: Jul 1 to Dec 15 2026.
    assigned = dict(con.execute("SELECT aa.employee_id, aa.asset_id FROM asset_assignments aa JOIN assets a ON a.asset_id = aa.asset_id "
                                "WHERE aa.returned_on IS NULL AND a.asset_type IN ('Laptop', 'Desktop')"))
    hotspot = rng.sample(sorted(assigned.values()), 5)
    sla_hours = {p: r for p, _, r in SLA}
    tickets = []
    start = datetime(2026, 7, 1, 8)
    end = datetime(2026, 12, 15, 17)
    total_minutes = int((end - start).total_seconds() // 60)
    for _ in range(2000):
        opened = start + timedelta(minutes=rng.randint(0, total_minutes))
        if opened.weekday() >= 5 and rng.random() < 0.8:
            opened -= timedelta(days=opened.weekday() - 4)
        cat = rng.choices(list(SUBJECTS), weights=[22, 20, 12, 22, 10, 8, 6])[0]
        prio = rng.choices(["P1", "P2", "P3", "P4"], weights=[4, 16, 55, 25])[0]
        requester = rng.choice(active_staff)
        asset = assigned.get(requester) if cat == "Hardware" and rng.random() < 0.35 else None
        if cat == "Hardware" and opened > datetime(2026, 9, 20) and rng.random() < 0.12:
            asset = rng.choice(hotspot)
        agent = rng.randint(1, 5)
        resp = opened + timedelta(minutes=rng.randint(3, 240) * (0.3 if prio in ("P1", "P2") else 1))
        resolve_h = rng.lognormvariate(0, 0.7) * sla_hours[prio] * 0.55 * SLOWNESS[cat]
        closed = opened + timedelta(hours=resolve_h)
        if closed > end or (end - opened).days < 2 and rng.random() < 0.5:
            status, closed_s = rng.choice(["Open", "In progress", "Waiting"]), None
        else:
            status, closed_s = "Closed", iso(closed.replace(microsecond=0))
        if resp > end:
            resp = None
        tickets.append((iso(opened.replace(microsecond=0)), iso(resp.replace(microsecond=0)) if resp else None, closed_s,
                        requester, agent, asset, cat, prio, status, rng.choice(SUBJECTS[cat])))
    # A handful of old tickets stuck in Waiting.
    for k in range(8):
        opened = datetime(2026, 11, 20, 9) + timedelta(days=k)
        tickets.append((iso(opened), iso(opened + timedelta(hours=2)), None, rng.choice(active_staff), rng.randint(1, 5), None,
                        "Network" if k % 2 else "CCTV", "P3", "Waiting", "Waiting on vendor"))
    con.executemany("INSERT INTO tickets(opened_at,first_response_at,closed_at,requester_id,assignee_id,asset_id,category,priority,status,subject) VALUES (?,?,?,?,?,?,?,?,?,?)", tickets)
    con.commit()
    con.close()
    return db_path


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "output" / "it_ops.db"
    out.parent.mkdir(parents=True, exist_ok=True)
    print("built", build(out))
