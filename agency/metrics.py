from datetime import datetime, timedelta
from . import db
from .config import AGENTS, now


def start_of(period):
    n = now().replace(hour=0, minute=0, second=0, microsecond=0)
    return n if period == "day" else n - timedelta(days=6)


def _dt(s):
    return datetime.fromisoformat(s) if s else None


def agent_stats(since=None):
    since = since or start_of("day")
    tasks = db.list_tasks()
    out = []
    for a in AGENTS:
        mine = [t for t in tasks if t["agent"] == a["id"]]
        done = [t for t in mine if t["status"] == "Completed"]
        done_p = [t for t in done if _dt(t["completed_at"]) >= since]
        durs = [(_dt(t["completed_at"]) - _dt(t["created_at"])).total_seconds() / 60 for t in done]
        out.append({"id": a["id"], "Employee": a["name"], "Role": a["title"],
                    "Completed (all time)": len(done), "Completed (period)": len(done_p),
                    "Pending": sum(t["status"] in ("Queued", "In Progress") for t in mine),
                    "Blocked": sum(t["status"] == "Blocked" for t in mine),
                    "Avg completion (min)": round(sum(durs) / len(durs), 2) if durs else 0.0,
                    "Output units (period)": sum(t["units"] or 0 for t in done_p),
                    "KPI": a["kpi_label"]})
    return out


def summary(since=None):
    tasks = db.list_tasks()
    since = since or start_of("day")
    return {"total": len(tasks),
            "running": sum(t["status"] == "In Progress" for t in tasks),
            "queued": sum(t["status"] == "Queued" for t in tasks),
            "blocked": sum(t["status"] == "Blocked" for t in tasks),
            "completed": sum(t["status"] == "Completed" for t in tasks),
            "completed_period": sum(t["status"] == "Completed" and _dt(t["completed_at"]) >= since for t in tasks)}


def completed_since(agent_id, since):
    return [t for t in db.list_tasks()
            if t["agent"] == agent_id and t["status"] == "Completed" and _dt(t["completed_at"]) >= since]
