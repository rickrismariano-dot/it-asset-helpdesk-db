-- IT asset and help desk database (SQLite). Portable to SQL Server / PostgreSQL with small type changes.
PRAGMA foreign_keys = ON;

CREATE TABLE departments (
  department_id INTEGER PRIMARY KEY,
  name          TEXT NOT NULL UNIQUE
);

CREATE TABLE employees (
  employee_id   INTEGER PRIMARY KEY,
  full_name     TEXT NOT NULL,
  email         TEXT NOT NULL UNIQUE,
  department_id INTEGER NOT NULL REFERENCES departments(department_id),
  is_it_agent   INTEGER NOT NULL DEFAULT 0 CHECK (is_it_agent IN (0, 1)),
  hired_on      TEXT NOT NULL,
  left_on       TEXT,
  CHECK (left_on IS NULL OR left_on >= hired_on)
);

CREATE TABLE vendors (
  vendor_id INTEGER PRIMARY KEY,
  name      TEXT NOT NULL UNIQUE
);

CREATE TABLE assets (
  asset_id      INTEGER PRIMARY KEY,
  asset_tag     TEXT NOT NULL UNIQUE,
  asset_type    TEXT NOT NULL CHECK (asset_type IN ('Laptop', 'Desktop', 'Monitor', 'Phone', 'Printer', 'Network', 'Camera')),
  model         TEXT NOT NULL,
  serial_no     TEXT NOT NULL UNIQUE,
  vendor_id     INTEGER NOT NULL REFERENCES vendors(vendor_id),
  purchased_on  TEXT NOT NULL,
  cost_php      REAL NOT NULL CHECK (cost_php >= 0),
  warranty_end  TEXT NOT NULL,
  status        TEXT NOT NULL DEFAULT 'In stock' CHECK (status IN ('In stock', 'Assigned', 'Repair', 'Retired')),
  CHECK (warranty_end >= purchased_on)
);

CREATE TABLE asset_assignments (
  assignment_id INTEGER PRIMARY KEY,
  asset_id      INTEGER NOT NULL REFERENCES assets(asset_id),
  employee_id   INTEGER NOT NULL REFERENCES employees(employee_id),
  assigned_on   TEXT NOT NULL,
  returned_on   TEXT,
  CHECK (returned_on IS NULL OR returned_on >= assigned_on)
);
CREATE INDEX ix_assign_asset ON asset_assignments(asset_id);
CREATE INDEX ix_assign_emp ON asset_assignments(employee_id);
-- One open assignment per asset.
CREATE UNIQUE INDEX ux_one_open_assignment ON asset_assignments(asset_id) WHERE returned_on IS NULL;

-- Keep asset status in step with assignments.
CREATE TRIGGER trg_assign_status AFTER INSERT ON asset_assignments
WHEN NEW.returned_on IS NULL
BEGIN
  UPDATE assets SET status = 'Assigned' WHERE asset_id = NEW.asset_id;
END;

CREATE TRIGGER trg_return_status AFTER UPDATE OF returned_on ON asset_assignments
WHEN OLD.returned_on IS NULL AND NEW.returned_on IS NOT NULL
BEGIN
  UPDATE assets SET status = 'In stock' WHERE asset_id = NEW.asset_id AND status = 'Assigned';
END;

-- A retired asset cannot be handed out.
CREATE TRIGGER trg_no_assign_retired BEFORE INSERT ON asset_assignments
WHEN (SELECT status FROM assets WHERE asset_id = NEW.asset_id) = 'Retired'
BEGIN
  SELECT RAISE(ABORT, 'cannot assign a retired asset');
END;

CREATE TABLE software_licenses (
  license_id     INTEGER PRIMARY KEY,
  product        TEXT NOT NULL UNIQUE,
  seats_owned    INTEGER NOT NULL CHECK (seats_owned >= 0),
  cost_per_seat  REAL NOT NULL CHECK (cost_per_seat >= 0),
  renews_on      TEXT NOT NULL
);

CREATE TABLE license_assignments (
  license_id  INTEGER NOT NULL REFERENCES software_licenses(license_id),
  employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
  assigned_on TEXT NOT NULL,
  PRIMARY KEY (license_id, employee_id)
);

CREATE TABLE sla_policies (
  priority       TEXT PRIMARY KEY CHECK (priority IN ('P1', 'P2', 'P3', 'P4')),
  response_hours REAL NOT NULL,
  resolve_hours  REAL NOT NULL
);

CREATE TABLE tickets (
  ticket_id     INTEGER PRIMARY KEY,
  opened_at     TEXT NOT NULL,
  first_response_at TEXT,
  closed_at     TEXT,
  requester_id  INTEGER NOT NULL REFERENCES employees(employee_id),
  assignee_id   INTEGER REFERENCES employees(employee_id),
  asset_id      INTEGER REFERENCES assets(asset_id),
  category      TEXT NOT NULL CHECK (category IN ('Hardware', 'Software', 'Network', 'Access', 'Email', 'Printer', 'CCTV')),
  priority      TEXT NOT NULL REFERENCES sla_policies(priority),
  status        TEXT NOT NULL CHECK (status IN ('Open', 'In progress', 'Waiting', 'Closed')),
  subject       TEXT NOT NULL,
  CHECK (closed_at IS NULL OR closed_at >= opened_at),
  CHECK ((status = 'Closed') = (closed_at IS NOT NULL))
);
CREATE INDEX ix_tickets_status ON tickets(status);
CREATE INDEX ix_tickets_opened ON tickets(opened_at);
CREATE INDEX ix_tickets_asset ON tickets(asset_id);

-- Report date is stored once so every view gives the same answer for the same data.
CREATE TABLE report_settings (
  id          INTEGER PRIMARY KEY CHECK (id = 1),
  report_date TEXT NOT NULL
);
