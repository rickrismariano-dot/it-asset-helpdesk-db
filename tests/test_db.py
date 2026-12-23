import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import build_db  # noqa: E402
import report  # noqa: E402


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "it_ops.db"
    build_db.build(path)
    con = sqlite3.connect(path)
    con.execute("PRAGMA foreign_keys = ON")
    yield con, path
    con.close()


@pytest.fixture()
def empty():
    con = sqlite3.connect(":memory:")
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((ROOT / "sql" / "schema.sql").read_text())
    con.executescript((ROOT / "sql" / "views.sql").read_text())
    con.execute("INSERT INTO report_settings VALUES (1, '2026-12-15')")
    con.execute("INSERT INTO departments VALUES (1, 'IT')")
    con.execute("INSERT INTO vendors VALUES (1, 'V')")
    con.executemany("INSERT INTO sla_policies VALUES (?,?,?)", [("P1", 0.5, 4), ("P3", 4, 24)])
    con.execute("INSERT INTO employees VALUES (1,'Agent A','a@example.com',1,1,'2020-01-01',NULL)")
    con.execute("INSERT INTO employees VALUES (2,'User B','b@example.com',1,0,'2020-01-01','2026-10-01')")
    con.execute("INSERT INTO assets VALUES (1,'T-1','Laptop','M','S1',1,'2024-01-01',1000,'2027-01-10','In stock')")
    yield con
    con.close()


def test_same_seed_same_data(tmp_path):
    a, b = tmp_path / "a.db", tmp_path / "b.db"
    build_db.build(a)
    build_db.build(b)
    q = "SELECT COUNT(*), SUM(julianday(opened_at)) FROM tickets"
    assert sqlite3.connect(a).execute(q).fetchone() == sqlite3.connect(b).execute(q).fetchone()


def test_sample_sizes(db):
    con, _ = db
    assert con.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] > 1900
    assert con.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == 120
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []


def test_assignment_trigger_sets_status(empty):
    empty.execute("INSERT INTO asset_assignments(asset_id, employee_id, assigned_on) VALUES (1, 1, '2026-01-01')")
    assert empty.execute("SELECT status FROM assets WHERE asset_id=1").fetchone()[0] == "Assigned"
    empty.execute("UPDATE asset_assignments SET returned_on='2026-02-01' WHERE asset_id=1")
    assert empty.execute("SELECT status FROM assets WHERE asset_id=1").fetchone()[0] == "In stock"


def test_one_open_assignment_per_asset(empty):
    empty.execute("INSERT INTO asset_assignments(asset_id, employee_id, assigned_on) VALUES (1, 1, '2026-01-01')")
    with pytest.raises(sqlite3.IntegrityError):
        empty.execute("INSERT INTO asset_assignments(asset_id, employee_id, assigned_on) VALUES (1, 2, '2026-01-02')")


def test_retired_asset_cannot_be_assigned(empty):
    empty.execute("UPDATE assets SET status='Retired' WHERE asset_id=1")
    with pytest.raises(sqlite3.IntegrityError, match="retired"):
        empty.execute("INSERT INTO asset_assignments(asset_id, employee_id, assigned_on) VALUES (1, 1, '2026-01-01')")


def test_closed_ticket_needs_closed_at(empty):
    with pytest.raises(sqlite3.IntegrityError):
        empty.execute("INSERT INTO tickets(opened_at,requester_id,category,priority,status,subject) VALUES ('2026-12-01 09:00',1,'Email','P3','Closed','x')")


def test_unknown_category_rejected(empty):
    with pytest.raises(sqlite3.IntegrityError):
        empty.execute("INSERT INTO tickets(opened_at,requester_id,category,priority,status,subject) VALUES ('2026-12-01 09:00',1,'Coffee','P3','Open','x')")


def test_sla_view_counts_breaches(empty):
    rows = [("2026-12-01 09:00:00", "2026-12-01 12:00:00", "P1"),   # 3 h, within 4 h
            ("2026-12-01 09:00:00", "2026-12-01 15:00:00", "P1"),   # 6 h, breach
            ("2026-12-02 09:00:00", "2026-12-02 20:00:00", "P3")]   # 11 h, within 24 h
    for o, c, p in rows:
        empty.execute("INSERT INTO tickets(opened_at,closed_at,requester_id,category,priority,status,subject) VALUES (?,?,1,'Email',?,'Closed','x')", (o, c, p))
    cat, closed, within, pct, avg = empty.execute("SELECT * FROM v_sla_by_category").fetchone()
    assert (cat, closed, within, pct) == ("Email", 3, 2, 66.7)


def test_offboarding_view_finds_leaver_with_device(empty):
    empty.execute("INSERT INTO asset_assignments(asset_id, employee_id, assigned_on) VALUES (1, 2, '2026-01-01')")
    rows = empty.execute("SELECT full_name, item_type, item FROM v_offboarding_gaps").fetchall()
    assert rows == [("User B", "Device", "T-1")]


def test_warranty_view_uses_report_date(empty):
    empty.execute("INSERT INTO asset_assignments(asset_id, employee_id, assigned_on) VALUES (1, 1, '2026-01-01')")
    assert empty.execute("SELECT asset_tag, days_left FROM v_warranty_expiring").fetchall() == [("T-1", 26)]
    empty.execute("UPDATE report_settings SET report_date='2026-06-01'")
    assert empty.execute("SELECT COUNT(*) FROM v_warranty_expiring").fetchone()[0] == 0


def test_license_flags(db):
    con, _ = db
    flags = dict(con.execute("SELECT product, flag FROM v_license_usage"))
    assert flags["AutoCAD LT"] == "Over-allocated"


def test_report_files(db, tmp_path):
    _, path = db
    html_path, md_path = report.build_report(path, tmp_path)
    page = html_path.read_text()
    assert "IT Operations Report" in page and "<svg" in page
    assert "resolved within SLA" in md_path.read_text()
