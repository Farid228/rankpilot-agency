"""What each employee does with a task. Returns (status, output, blocked_reason, units).
Uses Claude when ANTHROPIC_API_KEY is set; otherwise a clearly-labelled demo template."""
import re
from . import llm, metrics, seo
from .config import AGENT_BY_ID, now

DEMO = "\n\n_(Demo mode: template output. Set ANTHROPIC_API_KEY for AI-written work.)_"


def _count(text, default=1):
    m = re.search(r"\b(\d+)\s+(?:linkedin\s+)?(?:posts?|articles?|blog|emails?|drafts?|pieces)", text.lower())
    return min(int(m.group(1)), 10) if m else default


def _ai(agent_id, task, extra=""):
    a = AGENT_BY_ID[agent_id]
    sys = (f"You are {a['name']}, {a['title']} at RankPilot SEO Agency. {a['responsibilities']} "
           "Reply in concise Markdown with a concrete deliverable, no filler.")
    return llm.ask(sys, f"Task: {task['title']}\nDetails: {task['description']}\n{extra}")


def _topic(task):
    return (task["description"] or task["title"]).strip().rstrip(".")[:80]


def run(task):
    aid = task["agent"]
    text = f"{task['title']} {task['description']}"
    url = seo.find_url(text)

    if aid == "audit" or (aid == "onpage" and url):
        if not url:
            return "Blocked", "", "No URL provided. Please add the page URL (https://...) to the task.", 0
        try:
            a = seo.analyze(url)
        except Exception as e:
            return "Blocked", "", f"Could not fetch {url}: {type(e).__name__}", 0
        if aid == "audit":
            return "Completed", seo.audit_markdown(a), "", 1
        out = _ai("onpage", task, f"Current title: {a['title']}\nMeta: {a['description']}\nH1: {a['h1']}")
        if not out:
            kw = _topic({"description": "", "title": task["title"]})
            out = (f"## On-page recommendations for {url}\n- Current title ({len(a['title'])} chars): {a['title']}\n"
                   f"- Suggested title (<=60 chars): {kw[:40]} | {a['title'][:15]}\n"
                   f"- Meta description: write 120-155 chars with the target keyword and a call to action "
                   f"(current: {len(a['description'])} chars)\n- H1: exactly one, containing the main keyword "
                   f"(found {len(a['h1'])})\n- Add alt text to {a['no_alt']} image(s)\n- Add 2-3 internal links" + DEMO)
        return "Completed", out, "", 1

    if aid == "analytics" or aid == "pm":
        period = "week" if "week" in text.lower() else "day"
        st = metrics.agent_stats(metrics.start_of(period))
        sm = metrics.summary(metrics.start_of(period))
        lines = [f"## Agency report ({period}) - {now():%Y-%m-%d %H:%M}",
                 f"Tasks: {sm['total']} total | {sm['running']} running | {sm['queued']} queued | "
                 f"{sm['blocked']} blocked | {sm['completed']} completed", "",
                 "| Employee | Completed | Pending | Blocked | Avg min |", "|---|---|---|---|---|"]
        for s in st:
            lines.append(f"| {s['Employee']} | {s['Completed (period)']} | {s['Pending']} | {s['Blocked']} | {s['Avg completion (min)']} |")
        bott = [s["Employee"] for s in st if s["Blocked"]]
        lines.append(f"\nBottlenecks: {', '.join(bott) if bott else 'none'}")
        return "Completed", "\n".join(lines), "", 1

    out = _ai(aid, task)
    n = _count(text)
    topic = _topic(task)
    if out:
        return "Completed", out, "", n if aid in ("content", "links") else 1
    if aid == "keyword":
        mods = [("{t}", "Informational", "High"), ("best {t}", "Commercial", "High"), ("{t} guide", "Informational", "Medium"),
                ("{t} services", "Transactional", "High"), ("{t} cost", "Commercial", "Medium"),
                ("how to choose {t}", "Informational", "Medium"), ("{t} near me", "Local", "Low"),
                ("{t} tools", "Commercial", "Medium")]
        rows = "\n".join(f"| {m.format(t=topic.lower())} | {i} | {p} |" for m, i, p in mods)
        return "Completed", f"## Keyword set: {topic}\n| Keyword | Intent | Priority |\n|---|---|---|\n{rows}" + DEMO, "", 1
    if aid == "content":
        parts = [f"### Post {i}: {topic.title()} - angle {i}\n**Meta:** Practical tips on {topic.lower()} "
                 f"(angle {i}).\n**H2s:** What it is | Why it matters | 3 steps to start | FAQ\n"
                 f"**Intro:** If you are exploring {topic.lower()}, this post gives you a clear, practical starting point."
                 for i in range(1, n + 1)]
        return "Completed", "\n\n".join(parts) + DEMO, "", n
    if aid == "links":
        parts = [f"### Outreach draft {i}\n**Subject:** Resource idea for your {topic.lower()} readers\n"
                 f"Hi [Name], I enjoyed your article on {topic.lower()}. We published a guide that could help your readers. "
                 f"Would you consider linking to it? Happy to return the favour. Thanks, Nova" for i in range(1, n + 1)]
        return "Completed", "\n\n".join(parts) + DEMO, "", n
    if aid == "competitor":
        return "Completed", (f"## Competitor gap report: {topic}\n- Compare top 3 ranking pages for the main keyword\n"
                             "- Check: content depth, headings, backlinks, page speed\n- Gap ideas: FAQ section, comparison table, "
                             "original data\n- Next: hand gaps to Kira (keywords) and Wren (content)" + DEMO), "", 1
    return "Completed", "Done.", "", 1
