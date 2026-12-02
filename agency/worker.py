"""Background worker: picks Queued tasks (High priority first) and moves them
Queued -> In Progress -> Completed / Blocked, syncing every change to the ledger."""
import threading, time, logging
from . import agents, db, service
from .config import get, now

log = logging.getLogger("worker")
_started = False
PRIO = {"High": 0, "Medium": 1, "Low": 2}


def process_next():
    queued = [t for t in db.list_tasks() if t["status"] == "Queued"]
    if not queued:
        return False
    t = sorted(queued, key=lambda t: (PRIO.get(t["priority"], 1), t["created_at"]))[0]
    service.update(t["id"], status="In Progress", started_at=now().isoformat(timespec="seconds"))
    time.sleep(float(get("STEP_DELAY", "4")))  # so the Boss can watch the status change
    try:
        status, out, reason, units = agents.run(t)
    except Exception as e:
        status, out, reason, units = "Blocked", "", f"Agent error: {e}", 0
    f = dict(status=status, output=out, blocked_reason=reason, units=units)
    if status == "Completed":
        f["completed_at"] = now().isoformat(timespec="seconds")
    service.update(t["id"], **f)
    return True


def loop():
    from . import emailer
    while True:
        try:
            if not process_next():
                emailer.maybe_send_daily()
                time.sleep(2)
        except Exception as e:
            log.exception("worker error: %s", e)
            time.sleep(5)


def start():
    global _started
    if not _started:
        _started = True
        db.init()
        threading.Thread(target=loop, daemon=True, name="agency-worker").start()
