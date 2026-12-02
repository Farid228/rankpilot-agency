"""Real technical SEO checks on a live URL."""
import re, time

URL_RE = re.compile(r"https?://[^\s)>\"']+")


def find_url(text):
    m = URL_RE.search(text or "")
    return m.group(0).rstrip(".,;") if m else None


def fetch(url):
    import requests
    t = time.time()
    r = requests.get(url, timeout=12, headers={"User-Agent": "RankPilotBot/1.0"})
    return r, round(time.time() - t, 2)


def analyze(url):
    from bs4 import BeautifulSoup
    r, secs = fetch(url)
    s = BeautifulSoup(r.text, "html.parser")
    title = (s.title.string or "").strip() if s.title and s.title.string else ""
    md = s.find("meta", attrs={"name": "description"})
    desc = (md.get("content") or "").strip() if md else ""
    h1 = [h.get_text(" ", strip=True) for h in s.find_all("h1")]
    imgs = s.find_all("img")
    no_alt = [i for i in imgs if not (i.get("alt") or "").strip()]
    canon = s.find("link", rel="canonical")
    robots = s.find("meta", attrs={"name": "robots"})
    noindex = bool(robots and "noindex" in (robots.get("content") or "").lower())
    viewport = bool(s.find("meta", attrs={"name": "viewport"}))
    lang = (s.html.get("lang") if s.html else "") or ""
    words = len(s.get_text(" ", strip=True).split())
    issues = []

    def bad(sev, msg, pen):
        issues.append((sev, msg, pen))

    if r.status_code != 200: bad("High", f"HTTP status {r.status_code}", 25)
    if not r.url.startswith("https"): bad("High", "Page is not served over HTTPS", 15)
    if secs > 2: bad("Medium", f"Slow response ({secs}s)", 8)
    if not title: bad("High", "Missing <title>", 15)
    elif not 30 <= len(title) <= 60: bad("Medium", f"Title length {len(title)} (aim 30-60)", 5)
    if not desc: bad("High", "Missing meta description", 12)
    elif not 70 <= len(desc) <= 160: bad("Low", f"Meta description length {len(desc)} (aim 70-160)", 3)
    if len(h1) == 0: bad("High", "No H1 heading", 10)
    elif len(h1) > 1: bad("Low", f"{len(h1)} H1 headings (use one)", 3)
    if not canon: bad("Medium", "No canonical link", 5)
    if noindex: bad("High", "Page is set to noindex", 20)
    if not viewport: bad("Medium", "No viewport meta (mobile)", 8)
    if not lang: bad("Low", "No lang attribute on <html>", 2)
    if no_alt: bad("Medium", f"{len(no_alt)} of {len(imgs)} images lack alt text", min(10, len(no_alt)))
    if words < 300: bad("Low", f"Thin content ({words} words)", 4)
    score = max(0, 100 - sum(p for _, _, p in issues))
    return {"url": url, "final_url": r.url, "status": r.status_code, "seconds": secs, "title": title,
            "description": desc, "h1": h1, "images": len(imgs), "no_alt": len(no_alt), "words": words,
            "score": score, "issues": issues}


def audit_markdown(a):
    lines = [f"## Technical SEO audit: {a['url']}", f"**Health score: {a['score']}/100**",
             f"- HTTP status: {a['status']} | Response time: {a['seconds']}s | Words: {a['words']}",
             f"- Title: {a['title'] or '(none)'}", f"- Meta description: {a['description'] or '(none)'}",
             f"- H1: {', '.join(a['h1']) or '(none)'}", f"- Images: {a['images']} ({a['no_alt']} without alt)", "",
             "### Prioritised fixes"]
    order = {"High": 0, "Medium": 1, "Low": 2}
    for sev, msg, _ in sorted(a["issues"], key=lambda i: order[i[0]]):
        lines.append(f"- **{sev}**: {msg}")
    if not a["issues"]:
        lines.append("- No issues found.")
    return "\n".join(lines)
