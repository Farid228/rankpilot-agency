import sqlite3, threading, pathlib
from .config import DB_PATH, now

_lock = threading.Lock()


def _conn():
    pathlib.Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def q(sql, args=()):
    with _lock:
        c = _conn()
        try:
            return [dict(r) for r in c.execute(sql, args).fetchall()]
        finally:
            c.close()


def x(sql, args=()):
    with _lock:
        c = _conn()
        try:
            c.execute(sql, args)
            c.commit()
        finally:
            c.close()


def init():
    x("""CREATE TABLE IF NOT EXISTS tasks(
        id TEXT PRIMARY KEY, created_at TEXT, assigned_by TEXT, agent TEXT,
        title TEXT, description TEXT, priority TEXT, deadline TEXT,
        status TEXT, output TEXT, output_link TEXT, started_at TEXT,
        completed_at TEXT, blocked_reason TEXT, units INTEGER DEFAULT 0)""")
    x("""CREATE TABLE IF NOT EXISTS messages(
        id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, thread TEXT, role TEXT, content TEXT)""")
    x("CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT)")


def insert_task(title, description, agent, priority, deadline, assigned_by):
    n = (q("SELECT COUNT(*) AS n FROM tasks")[0]["n"]) + 1
    tid = f"T-{n:04d}"
    x("""INSERT INTO tasks(id,created_at,assigned_by,agent,title,description,priority,deadline,status,units)
         VALUES(?,?,?,?,?,?,?,?,?,0)""",
      (tid, now().isoformat(timespec="seconds"), assigned_by, agent, title, description,
       priority, deadline, "Queued"))
    return tid


def update_task(tid, **f):
    cols = ", ".join(f"{k}=?" for k in f)
    x(f"UPDATE tasks SET {cols} WHERE id=?", (*f.values(), tid))


def get_task(tid):
    r = q("SELECT * FROM tasks WHERE id=?", (tid,))
    return r[0] if r else None


def list_tasks():
    return q("SELECT * FROM tasks ORDER BY created_at DESC, id DESC")


def add_message(thread, role, content):
    x("INSERT INTO messages(ts,thread,role,content) VALUES(?,?,?,?)",
      (now().isoformat(timespec="seconds"), thread, role, content))


def get_messages(thread):
    return q("SELECT * FROM messages WHERE thread=? ORDER BY id", (thread,))


def meta_get(k, default=""):
    r = q("SELECT v FROM meta WHERE k=?", (k,))
    return r[0]["v"] if r else default


def meta_set(k, v):
    x("INSERT INTO meta(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, v))
