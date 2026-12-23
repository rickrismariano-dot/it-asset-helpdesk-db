-- Reporting views. Each answers one question an IT manager asks every week.

-- 1. Are we meeting SLA, by category?
CREATE VIEW v_sla_by_category AS
SELECT t.category,
       COUNT(*)                                                         AS closed_tickets,
       SUM((julianday(t.closed_at) - julianday(t.opened_at)) * 24 <= s.resolve_hours) AS within_sla,
       ROUND(100.0 * SUM((julianday(t.closed_at) - julianday(t.opened_at)) * 24 <= s.resolve_hours) / COUNT(*), 1) AS sla_pct,
       ROUND(AVG((julianday(t.closed_at) - julianday(t.opened_at)) * 24), 1) AS avg_resolve_hours
FROM tickets t JOIN sla_policies s ON s.priority = t.priority
WHERE t.status = 'Closed'
GROUP BY t.category;

-- 2. How old is the open backlog?
CREATE VIEW v_backlog_aging AS
WITH open_t AS (
  SELECT t.*, julianday((SELECT report_date FROM report_settings)) - julianday(t.opened_at) AS age_days
  FROM tickets t WHERE t.status <> 'Closed'
)
SELECT CASE WHEN age_days < 1 THEN '1. Under 1 day'
            WHEN age_days < 3 THEN '2. 1 to 3 days'
            WHEN age_days < 7 THEN '3. 3 to 7 days'
            ELSE '4. Over 7 days' END AS age_bucket,
       COUNT(*) AS open_tickets,
       SUM(priority IN ('P1', 'P2')) AS high_priority
FROM open_t GROUP BY age_bucket ORDER BY age_bucket;

-- 3. Which assigned devices lose warranty in the next 90 days?
CREATE VIEW v_warranty_expiring AS
SELECT a.asset_tag, a.asset_type, a.model, a.warranty_end, e.full_name AS assigned_to, d.name AS department,
       CAST(julianday(a.warranty_end) - julianday((SELECT report_date FROM report_settings)) AS INTEGER) AS days_left
FROM assets a
JOIN asset_assignments aa ON aa.asset_id = a.asset_id AND aa.returned_on IS NULL
JOIN employees e ON e.employee_id = aa.employee_id
JOIN departments d ON d.department_id = e.department_id
WHERE a.warranty_end BETWEEN (SELECT report_date FROM report_settings) AND date((SELECT report_date FROM report_settings), '+90 days')
ORDER BY a.warranty_end;

-- 4. Software seats: owned vs used, and money on unused seats.
CREATE VIEW v_license_usage AS
SELECT l.product, l.seats_owned, COUNT(la.employee_id) AS seats_used,
       l.seats_owned - COUNT(la.employee_id) AS seats_free,
       CASE WHEN COUNT(la.employee_id) > l.seats_owned THEN 'Over-allocated'
            WHEN COUNT(la.employee_id) < 0.7 * l.seats_owned THEN 'Under-used'
            ELSE 'OK' END AS flag,
       ROUND(MAX(l.seats_owned - COUNT(la.employee_id), 0) * l.cost_per_seat, 2) AS unused_cost_php,
       l.renews_on
FROM software_licenses l LEFT JOIN license_assignments la ON la.license_id = l.license_id
GROUP BY l.license_id ORDER BY unused_cost_php DESC;

-- 5. Offboarding gaps: people who left but still hold devices or licenses (a security risk).
CREATE VIEW v_offboarding_gaps AS
SELECT e.full_name, d.name AS department, e.left_on, 'Device' AS item_type, a.asset_tag AS item
FROM employees e
JOIN departments d ON d.department_id = e.department_id
JOIN asset_assignments aa ON aa.employee_id = e.employee_id AND aa.returned_on IS NULL
JOIN assets a ON a.asset_id = aa.asset_id
WHERE e.left_on IS NOT NULL
UNION ALL
SELECT e.full_name, d.name, e.left_on, 'License', l.product
FROM employees e
JOIN departments d ON d.department_id = e.department_id
JOIN license_assignments la ON la.employee_id = e.employee_id
JOIN software_licenses l ON l.license_id = la.license_id
WHERE e.left_on IS NOT NULL
ORDER BY 3, 1;

-- 6. Problem devices: 3 or more tickets in the last 90 days (replace or repair candidates).
CREATE VIEW v_asset_hotspots AS
SELECT a.asset_tag, a.asset_type, a.model, a.purchased_on, COUNT(*) AS tickets_90d,
       GROUP_CONCAT(DISTINCT t.category) AS categories
FROM tickets t JOIN assets a ON a.asset_id = t.asset_id
WHERE t.opened_at >= date((SELECT report_date FROM report_settings), '-90 days')
GROUP BY a.asset_id HAVING COUNT(*) >= 3
ORDER BY tickets_90d DESC, a.asset_tag;

-- 7. Agent workload and speed.
CREATE VIEW v_agent_workload AS
SELECT e.full_name AS agent,
       SUM(t.status <> 'Closed') AS open_now,
       SUM(t.status = 'Closed') AS closed,
       ROUND(AVG(CASE WHEN t.first_response_at IS NOT NULL THEN (julianday(t.first_response_at) - julianday(t.opened_at)) * 24 END), 2) AS avg_first_response_h,
       ROUND(AVG(CASE WHEN t.status = 'Closed' THEN (julianday(t.closed_at) - julianday(t.opened_at)) * 24 END), 1) AS avg_resolve_h
FROM employees e JOIN tickets t ON t.assignee_id = e.employee_id
WHERE e.is_it_agent = 1
GROUP BY e.employee_id ORDER BY open_now DESC;

-- 8. Monthly ticket volume for trend charts.
CREATE VIEW v_monthly_volume AS
SELECT substr(opened_at, 1, 7) AS month, COUNT(*) AS opened,
       SUM(status = 'Closed') AS closed_so_far
FROM tickets GROUP BY month ORDER BY month;
