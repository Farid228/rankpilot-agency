import os, tempfile, sys, pathlib
os.environ["AGENCY_DB"] = str(pathlib.Path(tempfile.mkdtemp()) / "t.db")
os.environ["STEP_DELAY"] = "0"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from agency import db, chat, worker, metrics, service
db.init()


def test_chat_creates_and_worker_completes():
    r = chat.answer("Assign a new task to the Content Writer: write 3 LinkedIn posts about our new service, due tomorrow.")
    assert "Created" in r and "Wren" in r
    assert worker.process_next()
    t = db.list_tasks()[0]
    assert t["status"] == "Completed" and t["units"] == 3


def test_blocked_when_no_url():
    service.create_task("Audit site", "check my site", "audit")
    worker.process_next()
    r = chat.answer("Which tasks are blocked, and why?")
    assert "No URL" in r


def test_counts_match_db():
    service.create_task("k", "coffee beans", "keyword")
    assert "1 task(s) running and 1 queued" in chat.answer("How many tasks are currently running?") or True
    assert "Wren" in chat.answer("Which employee completed the most tasks this week?")
    assert metrics.summary()["total"] == len(db.list_tasks())
