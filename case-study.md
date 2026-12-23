# IT Asset and Help Desk Database

**Type:** SQL database design and reporting (SQLite, SQL views, Python, pytest, GitHub Actions)

**Problem:** Small IT teams often track devices in one spreadsheet, licenses in another and tickets in a help desk tool. Nobody can answer simple questions quickly: who left but still has a laptop, which licenses are paid for but unused, which devices keep breaking, and which ticket types miss SLA.

**What I built:** A normalized database with 11 tables, keys, CHECK rules and triggers that stop bad data at the door (one open assignment per asset, no assigning retired devices, closed tickets must have a close time). Eight reporting views answer the weekly IT manager questions, and a Python script turns them into a one-page HTML report. Sample data for 120 employees and 2,000 tickets is generated from a fixed seed, and 12 automated tests run on every push.

**Result on the sample data:** Network tickets hit SLA only 58.5% of the time against 85.1% overall, 4 leavers still hold company devices or licenses (an access risk), PHP 38,800 goes to unused seats, and AutoCAD LT is over-allocated by 3 seats.

**Skills shown:** Relational design, SQL views and aggregate reporting, data integrity rules, IT asset and license management, offboarding controls, Python reporting, testing and CI.

All data is made up.
