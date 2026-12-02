from . import db, ledger


def create_task(title, description, agent, priority="Medium", deadline="", assigned_by="Boss"):
    tid = db.insert_task(title, description, agent, priority, deadline, assigned_by)
    ledger.sync(db.get_task(tid))
    return tid


def update(tid, **fields):
    db.update_task(tid, **fields)
    ledger.sync(db.get_task(tid))
