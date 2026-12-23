# IT Asset and Help Desk Database

A relational database for a small IT team: assets, assignments, software licenses, SLA policies and help desk tickets, with reporting views and a one-page HTML report. Built in SQLite so it runs anywhere with Python, and written in plain SQL that moves to SQL Server, PostgreSQL or Dataverse-backed reporting with small type changes.

![Report screenshot](screenshot.png)

## What is in it
- **Schema (`sql/schema.sql`):** 11 tables with primary and foreign keys, CHECK rules (valid categories, priorities, statuses, dates in order), a unique partial index so an asset has only one open assignment, and triggers that keep asset status in step with assignments and block handing out retired assets.
- **Reporting views (`sql/views.sql`):** SLA by category, backlog aging, warranty ending in 90 days, license seats vs use with unused cost, offboarding gaps (leavers still holding devices or licenses), problem devices with 3+ tickets in 90 days, agent workload, monthly volume. Every view reads the report date from one settings row, so results are repeatable.
- **Sample data (`src/build_db.py`):** 120 made-up employees, 290+ assets, 8 software products and about 2,000 tickets from July to December 2026, generated from a fixed seed.
- **Report (`src/report.py`):** KPI cards, SVG bar charts and tables in a single HTML file, plus a Markdown summary.

## Findings in the sample data
- 85.1% of tickets resolved within SLA overall, but Network (58.5%) and CCTV (65.8%) tickets miss most.
- 4 people who left still hold devices or licenses.
- PHP 38,800 a year goes to unused seats, mostly Zoom Pro; AutoCAD LT is over-allocated (15 users on 12 seats).
- 11 devices had 3 or more tickets in 90 days and are repair or replace candidates.

## Run it
```
python src/build_db.py      # creates output/it_ops.db
python src/report.py        # writes output/report.html and output/summary.md
pytest -q                   # 12 tests
```
Open `output/it_ops.db` in DB Browser for SQLite, Power BI (ODBC) or Excel to explore.

## Tests
12 pytest tests cover repeatable seeding, foreign key integrity, the assignment triggers, the one-open-assignment rule, CHECK constraints, exact SLA breach counting on a hand-made fixture, the offboarding and warranty views (including the report date setting) and the report output. GitHub Actions runs them, builds the database and uploads the report on every push.

All names, companies and figures are made up.

Author: Rickris Mariano. License: MIT.
