"""Daily email bulletin to the Boss (Gmail SMTP). Without credentials it saves the
HTML to data/outbox/ instead of sending."""
import smtplib, pathlib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from . import db, metrics
from .config import AGENT_BY_ID, ROOT, get, now


def build_report():
    since = metrics.start_of("day")
    tasks = db.list_tasks()
    done = [t for t in tasks if t["status"] == "Completed" and t["completed_at"] >= since.isoformat()]
    prog = [t for t in tasks if t["status"] in ("In Progress", "Queued")]
    blocked = [t for t in tasks if t["status"] == "Blocked"]
    nm = lambda t: AGENT_BY_ID[t["agent"]]["name"]
    li = lambda items, f: "".join(f"<li>{f(t)}</li>" for t in items) or "<li>none</li>"
    kpis = "".join(f"<tr><td>{s['Employee']}</td><td>{s['Completed (period)']}</td><td>{s['Pending']}</td>"
                   f"<td>{s['Blocked']}</td><td>{s['Output units (period)']} {s['KPI']}</td></tr>"
                   for s in metrics.agent_stats(since))
    html = f"""<h2>RankPilot SEO Agency - Daily Status ({now():%Y-%m-%d})</h2>
<h3>Completed today ({len(done)})</h3><ul>{li(done, lambda t: f"{t['id']} {nm(t)}: {t['title']}")}</ul>
<h3>In progress / queued ({len(prog)})</h3><ul>{li(prog, lambda t: f"{t['id']} {nm(t)}: {t['title']} [{t['status']}]")}</ul>
<h3>Blocked ({len(blocked)})</h3><ul>{li(blocked, lambda t: f"{t['id']} {nm(t)}: {t['title']} - {t['blocked_reason']}")}</ul>
<h3>KPIs per employee (today)</h3><table border="1" cellpadding="4" cellspacing="0">
<tr><th>Employee</th><th>Completed</th><th>Pending</th><th>Blocked</th><th>Output</th></tr>{kpis}</table>"""
    return f"Agency daily status {now():%Y-%m-%d}", html


def send(force=False):
    subject, html = build_report()
    user, pw, to = get("GMAIL_USER"), get("GMAIL_APP_PASSWORD"), get("BOSS_EMAIL")
    if not (user and pw and to):
        out = ROOT / "data" / "outbox"
        out.mkdir(parents=True, exist_ok=True)
        p = out / f"report_{now():%Y%m%d_%H%M}.html"
        p.write_text(html, encoding="utf-8")
        return f"Dry run (no Gmail credentials). Saved {p}"
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.attach(MIMEText(html, "html"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(user, pw)
        s.sendmail(user, [to], msg.as_string())
    return f"Sent to {to}"


def maybe_send_daily():
    today = f"{now():%Y-%m-%d}"
    if now().hour >= int(get("REPORT_HOUR", "8")) and db.meta_get("last_report") != today:
        db.meta_set("last_report", today)
        db.meta_set("last_report_result", send())


if __name__ == "__main__":
    db.init()
    print(send(force=True))
