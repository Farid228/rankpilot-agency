import os, json, pathlib
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
TZ = ZoneInfo(os.getenv("AGENCY_TZ", "Europe/Riga"))
DB_PATH = os.getenv("AGENCY_DB", str(ROOT / "data" / "agency.db"))
AGENTS = json.loads((ROOT / "config" / "agents.json").read_text(encoding="utf-8"))
AGENT_BY_ID = {a["id"]: a for a in AGENTS}
STATUSES = ["Queued", "In Progress", "Blocked", "Completed"]
PRIORITIES = ["High", "Medium", "Low"]


def now() -> datetime:
    return datetime.now(TZ)


def get(name: str, default: str = "") -> str:
    """Read a setting from environment variables, then Streamlit secrets."""
    v = os.getenv(name)
    if v:
        return v
    try:
        import streamlit as st
        return str(st.secrets.get(name, default))
    except Exception:
        return default
