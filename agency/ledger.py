"""Ledger bridge: every task change is written to the Google Sheet (if configured)
and always to data/ledger.csv (local mirror)."""
import csv, json, logging
from . import db
from .config import AGENT_BY_ID, ROOT, get

log = logging.getLogger("ledger")
HEADER = ["Task ID", "Timestamp", "Assigned By", "Agent Name", "Task Description", "Priority",
          "Status", "Output / Result Link", "Completion Time"]
_ws = None


def _row(t):
    agent = AGENT_BY_ID[t["agent"]]
    base = get("BASE_URL", "http://localhost:8501").rstrip("/")
    link = f"{base}/?task={t['id']}"
    return [t["id"], t["created_at"], t["assigned_by"], f"{agent['name']} ({agent['title']})",
            f"{t['title']} - {t['description']}"[:500], t["priority"], t["status"],
            link if t["status"] == "Completed" else "", t["completed_at"] or ""]


def _worksheet():
    global _ws
    if _ws is not None:
        return _ws
    creds, sheet_id = get("GOOGLE_SERVICE_ACCOUNT_JSON"), get("SHEET_ID")
    if not creds or not sheet_id:
        return None
    import gspread
    gc = gspread.service_account_from_dict(json.loads(creds))
    ws = gc.open_by_key(sheet_id).sheet1
    if ws.row_values(1) != HEADER:
        ws.update(range_name="A1", values=[HEADER])
    _ws = ws
    return ws


def _write_csv():
    p = ROOT / "data" / "ledger.csv"
    p.parent.mkdir(exist_ok=True)
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        for t in reversed(db.list_tasks()):
            w.writerow(_row(t))


def sync(t):
    """Upsert one task into the Sheet and refresh the local CSV mirror."""
    global _ws
    _write_csv()
    try:
        ws = _worksheet()
        if ws is None:
            db.meta_set("sheet_status", "not configured (local CSV ledger only)")
            return
        row = _row(t)
        cell = ws.find(t["id"], in_column=1)
        if cell:
            ws.update(range_name=f"A{cell.row}", values=[row])
        else:
            ws.append_row(row, value_input_option="USER_ENTERED")
        db.meta_set("sheet_status", "connected")
    except Exception as e:  # never crash the agency because of the sheet
        _ws = None
        log.warning("Sheet sync failed: %s", e)
        db.meta_set("sheet_status", f"error: {e}")


def test():
    """Diagnostic used by the dashboard button."""
    global _ws
    _ws = None
    creds, sid = get("GOOGLE_SERVICE_ACCOUNT_JSON"), get("SHEET_ID")
    if not creds:
        return "GOOGLE_SERVICE_ACCOUNT_JSON not found in settings (.streamlit/secrets.toml not read or key missing)"
    if not sid:
        return "SHEET_ID not found in settings"
    try:
        json.loads(creds)
    except Exception as e:
        return f"JSON in settings is invalid: {type(e).__name__}"
    try:
        ws = _worksheet()
        return f"OK: connected to sheet '{ws.spreadsheet.title}'"
    except Exception as e:
        return f"Connection error: {type(e).__name__}: {str(e)[:300]}"


def sync_all():
    for t in reversed(db.list_tasks()):
        sync(t)
    return db.meta_get("sheet_status")
