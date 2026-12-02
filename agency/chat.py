"""Project Manager / employee chat. Answers come from the database (same data as the
Sheet and dashboard). Chat can also create tasks."""
import re
from datetime import timedelta
from . import db, llm, metrics, service
from .config import AGENTS, AGENT_BY_ID, now

HELP = ("I can answer from live ledger data. Try: *How many tasks are running?*, *Which tasks are blocked and why?*, "
        "*Which employee completed the most tasks this week?*, *How many posts were published today?*, "
        "*What is the status of the link building team?*, or *Assign a new task to the Content Writer: write 3 posts "
        "about our service, due tomorrow.*")


def find_agent(text):
    t = text.lower()
    best = None
    for a in AGENTS:
        for k in [a["name"].lower(), a["title"].lower()] + a["aliases"]:
            if re.search(rf"\b{re.escape(k)}\b", t) and (best is None or len(k) > best[1]):
                best = (a["id"], len(k))
    return best[0] if best else None


def parse_due(text):
    t, d = text.lower(), now().date()
    if "tomorrow" in t: return str(d + timedelta(days=1))
    if "today" in t: return str(d)
    m = re.search(r"in (\d+) days?", t)
    if m: return str(d + timedelta(days=int(m.group(1))))
    if "next week" in t: return str(d + timedelta(days=7))
    return str(d + timedelta(days=3))


def _fmt(t):
    a = AGENT_BY_ID[t["agent"]]["name"]
    return f"`{t['id']}` {a}: {t['title']} ({t['status']})"


def _create(text, scope):
    m = re.search(r"(?:assign|create|add)\s+(?:a\s+)?(?:new\s+)?task(?:\s+(?:to|for)\s+(?:the\s+)?(?P<who>[^:,\-]+?))?\s*[:,\-]\s*(?P<what>.+)", text, re.I | re.S)
    if not m:
        return None
    who = find_agent(m.group("who") or "") or find_agent(text) or scope or "pm"
    what = re.sub(r",?\s*due\s+.*$", "", m.group("what").strip(), flags=re.I).strip()
    prio = "High" if re.search(r"urgent|high priority|asap", text, re.I) else "Medium"
    due = parse_due(text)
    tid = service.create_task(what[:80].capitalize(), what, who, prio, due, assigned_by="Boss (chat)")
    a = AGENT_BY_ID[who]
    return f"Done. Created `{tid}` for **{a['name']}** ({a['title']}): *{what}* | priority {prio} | due {due}. It is now in the ledger as Queued."


def answer(text, scope=None):
    """scope=None -> talking to the PM; scope=agent id -> talking to that employee."""
    t = text.lower()
    tasks = db.list_tasks()
    target = find_agent(text) if scope is None else scope
    day = metrics.start_of("day")

    r = _create(text, scope)
    if r: return r
    pool = [x for x in tasks if x["agent"] == target] if target else tasks
    who = f"{AGENT_BY_ID[target]['name']}'s" if target else "the agency's"

    if "block" in t:
        b = [x for x in pool if x["status"] == "Blocked"]
        if not b: return f"No blocked tasks in {who} queue."
        return f"{len(b)} blocked task(s):\n" + "\n".join(f"- {_fmt(x)} - reason: {x['blocked_reason']}" for x in b)
    if "most" in t and "complet" in t:
        st = sorted(metrics.agent_stats(metrics.start_of("week")), key=lambda s: -s["Completed (period)"])
        top = st[0]
        if top["Completed (period)"] == 0: return "No tasks have been completed in the last 7 days yet."
        return (f"**{top['Employee']}** ({top['Role']}) completed the most tasks in the last 7 days: "
                f"{top['Completed (period)']}. Next: " + ", ".join(f"{s['Employee']} {s['Completed (period)']}" for s in st[1:4]) + ".")
    if re.search(r"post|article|blog|content", t) and "today" in t:
        d = metrics.completed_since("content", day)
        n = sum(x["units"] for x in d)
        if not d: return "No posts have been created today. Platform: dashboard/ledger (drafts are not auto-published)."
        def plat(x):
            s = (x["title"] + " " + x["description"]).lower()
            found = [p for p in ("linkedin", "twitter", "facebook", "instagram", "blog", "website") if p in s]
            return ", ".join(found) or "blog/website"
        return f"{n} post(s) created today by Wren:\n" + "\n".join(
            f"- {_fmt(x)} | platform: {plat(x)} | {x['completed_at'][11:16]}" for x in d)
    if re.search(r"lead|outreach|link", t) and ("today" in t or "team" in t or "status" in t) and target in (None, "links"):
        d = metrics.completed_since("links", day)
        pend = [x for x in tasks if x["agent"] == "links" and x["status"] in ("Queued", "In Progress")]
        return (f"Link building team (Nova): {sum(x['units'] for x in d)} outreach draft(s) today, "
                f"{len(pend)} pending.\n" + "\n".join(f"- {_fmt(x)}" for x in d))
    if target and re.search(r"status|doing|working|current|complete|done|team|how", t):
        mine = [x for x in tasks if x["agent"] == target]
        a = AGENT_BY_ID[target]
        cur = [x for x in mine if x["status"] == "In Progress"]
        done_today = metrics.completed_since(target, day)
        s = (f"**{a['name']}** ({a['title']}): {'active' if cur else 'idle'}. "
             f"Completed today: {len(done_today)} ({sum(x['units'] for x in done_today)} {a['kpi_label']}). "
             f"Queued: {sum(x['status']=='Queued' for x in mine)}, blocked: {sum(x['status']=='Blocked' for x in mine)}.")
        if cur: s += f"\nWorking on: {_fmt(cur[0])}"
        if done_today: s += "\nCompleted today:\n" + "\n".join(f"- {_fmt(x)}" for x in done_today)
        return s
    if re.search(r"how many.*(running|task|project)|currently running|in progress|running", t):
        run = [x for x in pool if x["status"] == "In Progress"]
        q_ = [x for x in pool if x["status"] == "Queued"]
        s = f"{len(run)} task(s) running and {len(q_)} queued in {who} board ({len(pool)} total)."
        return s + ("\n" + "\n".join(f"- {_fmt(x)}" for x in run) if run else "")
    if re.search(r"summary|report|overview|status", t):
        sm = metrics.summary(day)
        return (f"Agency status: {sm['total']} tasks total | {sm['running']} running | {sm['queued']} queued | "
                f"{sm['blocked']} blocked | {sm['completed']} completed ({sm['completed_period']} today).")
    # optional AI fallback, grounded in real data
    ctx = "\n".join(f"{x['id']} | {AGENT_BY_ID[x['agent']]['name']} | {x['title']} | {x['status']} | {x['priority']} | "
                    f"blocked: {x['blocked_reason']}" for x in pool[:60])
    ai = llm.ask("You are the agency Project Manager. Answer ONLY from the task data given. If the data does not "
                 "contain the answer, say so.", f"Question: {text}\n\nTask data:\n{ctx}", 600)
    return ai or HELP


def reply(thread, text):
    db.add_message(thread, "user", text)
    r = answer(text, None if thread == "pm" else thread)
    db.add_message(thread, "assistant", r)
    return r
