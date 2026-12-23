"""Turn the reporting views into a one-page HTML report and a Markdown summary.

Usage: python src/report.py [path/to/it_ops.db] [output_dir]
"""
from __future__ import annotations

import html
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def query(con: sqlite3.Connection, view: str) -> tuple[list[str], list[tuple]]:
    cur = con.execute(f"SELECT * FROM {view}")  # view names come from this file only
    return [d[0] for d in cur.description], cur.fetchall()


def kpis(con: sqlite3.Connection) -> dict:
    one = lambda sql: con.execute(sql).fetchone()[0]
    closed = one("SELECT COUNT(*) FROM tickets WHERE status='Closed'")
    within = one("SELECT SUM(within_sla) FROM v_sla_by_category")
    return {
        "report_date": one("SELECT report_date FROM report_settings"),
        "tickets": one("SELECT COUNT(*) FROM tickets"),
        "open": one("SELECT COUNT(*) FROM tickets WHERE status<>'Closed'"),
        "sla_pct": round(100 * within / closed, 1) if closed else 0.0,
        "assets": one("SELECT COUNT(*) FROM assets WHERE status<>'Retired'"),
        "offboarding_people": one("SELECT COUNT(DISTINCT full_name) FROM v_offboarding_gaps"),
        "unused_license_php": one("SELECT ROUND(SUM(unused_cost_php),2) FROM v_license_usage"),
    }


def bar_chart(rows: list[tuple[str, float]], max_value: float, suffix: str = "", width: int = 520, threshold: float | None = None) -> str:
    bar_h, gap, label_w = 22, 8, 90
    h = len(rows) * (bar_h + gap)
    parts = [f'<svg width="{width}" height="{h}" xmlns="http://www.w3.org/2000/svg" font-family="Inter, Arial" font-size="12">']
    usable = width - label_w - 60
    for i, (label, value) in enumerate(rows):
        y = i * (bar_h + gap)
        w = max(2, usable * value / max_value) if max_value else 2
        color = "#c2410c" if threshold is not None and value < threshold else "#1f5f99"
        parts.append(f'<text x="0" y="{y + 15}" fill="#33414f">{html.escape(label)}</text>')
        parts.append(f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" rx="3" fill="{color}"/>')
        parts.append(f'<text x="{label_w + w + 6:.1f}" y="{y + 15}" fill="#33414f">{value:g}{suffix}</text>')
    if threshold is not None and max_value:
        x = label_w + usable * threshold / max_value
        parts.append(f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{h}" stroke="#7a8794" stroke-dasharray="4 3"/>')
    parts.append("</svg>")
    return "".join(parts)


def table(cols: list[str], rows: list[tuple], limit: int = 8) -> str:
    head = "".join(f"<th>{html.escape(c.replace('_', ' '))}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td>{html.escape('' if v is None else str(v))}</td>" for v in r) + "</tr>" for r in rows[:limit])
    more = f'<p class="more">+ {len(rows) - limit} more rows in the database</p>' if len(rows) > limit else ""
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>{more}"


def build_report(db: Path, out_dir: Path) -> tuple[Path, Path]:
    con = sqlite3.connect(db)
    k = kpis(con)
    _, sla = query(con, "v_sla_by_category")
    sla_sorted = sorted(sla, key=lambda r: r[3])
    _, monthly = query(con, "v_monthly_volume")
    lic_c, lic = query(con, "v_license_usage")
    off_c, off = query(con, "v_offboarding_gaps")
    war_c, war = query(con, "v_warranty_expiring")
    hot_c, hot = query(con, "v_asset_hotspots")
    age_c, age = query(con, "v_backlog_aging")
    worst = sla_sorted[0]

    css = (ROOT / "src" / "report.css").read_text()
    cards = [("Tickets (Jul to Dec)", f"{k['tickets']:,}"), ("Open now", k["open"]), ("Resolved within SLA", f"{k['sla_pct']}%"),
             ("Active assets", k["assets"]), ("Leavers still holding items", k["offboarding_people"]),
             ("Unused license spend", f"PHP {k['unused_license_php']:,.0f}")]
    card_html = "".join(f'<div class="card"><div class="k">{a}</div><div class="v">{b}</div></div>' for a, b in cards)
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>IT Operations Report</title><style>{css}</style></head><body>
<header><h1>IT Operations Report</h1><p>Help desk SLA, assets, licenses and offboarding risk. Data as of {k['report_date']}. Sample data only.</p></header>
<main>
<div class="cards">{card_html}</div>
<div class="grid">
 <section><h2>{html.escape(worst[0])} tickets miss SLA most ({worst[3]}% on time)</h2>{bar_chart([(r[0], r[3]) for r in sla_sorted], 100, "%", threshold=85)}
 <p class="note">Dashed line is the 85% target. Orange bars are under target.</p></section>
 <section><h2>Tickets opened per month</h2>{bar_chart([(r[0], r[1]) for r in monthly], max(r[1] for r in monthly))}
 <p class="note">December runs to the 15th.</p></section>
</div>
<div class="grid">
 <section><h2>Leavers still holding devices or licenses</h2>{table(off_c, off, 6)}</section>
 <section><h2>Software seats</h2>{table(['product', 'seats_owned', 'seats_used', 'flag', 'unused_cost_php'], [(r[0], r[1], r[2], r[4], r[5]) for r in lic], 8)}</section>
</div>
<div class="grid">
 <section><h2>Devices with 3+ tickets in 90 days</h2>{table(hot_c[:5], [r[:5] for r in hot], 6)}</section>
 <section><h2>Warranty ending in 90 days</h2>{table(['asset_tag', 'model', 'warranty_end', 'assigned_to', 'days_left'], [(r[0], r[2], r[3], r[4], r[6]) for r in war], 6)}
 <h2 style="margin-top:14px">Open backlog by age</h2>{table(age_c, age)}</section>
</div>
</main></body></html>"""
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / "report.html"
    html_path.write_text(page, encoding="utf-8")

    md = [f"# IT Operations Report ({k['report_date']})", "",
          f"- Tickets: {k['tickets']:,}, open now: {k['open']}, resolved within SLA: {k['sla_pct']}%",
          f"- Lowest SLA category: {worst[0]} at {worst[3]}% (avg {worst[4]} h to resolve)",
          f"- Leavers still holding devices or licenses: {k['offboarding_people']}",
          f"- Money on unused software seats: PHP {k['unused_license_php']:,.2f}",
          f"- Over-allocated products: {', '.join(r[0] for r in lic if r[4] == 'Over-allocated') or 'none'}",
          f"- Devices with 3+ tickets in 90 days: {len(hot)}", f"- Assigned devices losing warranty in 90 days: {len(war)}", ""]
    md_path = out_dir / "summary.md"
    md_path.write_text("\n".join(md), encoding="utf-8")
    con.close()
    return html_path, md_path


if __name__ == "__main__":
    db = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "output" / "it_ops.db"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "output"
    for p in build_report(db, out):
        print("wrote", p)
