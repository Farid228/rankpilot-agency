import hmac
from datetime import date, datetime
import pandas as pd
import streamlit as st
from agency import chat, db, emailer, ledger, metrics, service, worker
from agency.config import AGENTS, AGENT_BY_ID, PRIORITIES, STATUSES, get, now

st.set_page_config(page_title="Boss Command Center", page_icon="🧭", layout="wide")


@st.cache_resource
def boot():
    worker.start()
    return True


boot()
LABEL = {a["id"]: f"{a['name']} - {a['title']}" for a in AGENTS}

# ---------------- Login (Boss only) ----------------
if not st.session_state.get("auth"):
    st.title("🧭 RankPilot SEO Agency - Boss Login")
    with st.form("login"):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in"):
            ok_u = hmac.compare_digest(u, get("BOSS_USER", "boss"))
            ok_p = hmac.compare_digest(p, get("BOSS_PASSWORD", "AgencyBoss2026!"))
            if ok_u and ok_p:
                st.session_state["auth"] = True
                st.rerun()
            st.error("Wrong credentials")
    st.stop()

page = st.sidebar.radio("Boss Command Center", ["Assign Task", "Live Task Board", "Reports", "Chat", "Employees"])
st.sidebar.caption(f"Ledger: {db.meta_get('sheet_status', 'starting...')}")
st.sidebar.caption(f"Last daily email: {db.meta_get('last_report_result', 'not sent yet')}")
if st.sidebar.button("Send daily email now"):
    st.sidebar.info(emailer.send(force=True))
if st.sidebar.button("Test Google Sheet"):
    st.sidebar.info(ledger.test())
if st.sidebar.button("Sync all tasks to Sheet"):
    st.sidebar.info(ledger.sync_all())
if st.sidebar.button("Log out"):
    st.session_state.clear()
    st.rerun()


def df_tasks():
    rows = db.list_tasks()
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["Employee"] = df["agent"].map(lambda a: AGENT_BY_ID[a]["name"])
    return df


# ---------------- A) Assign ----------------
if page == "Assign Task":
    st.header("Assign a task")
    with st.form("assign", clear_on_submit=True):
        title = st.text_input("Title")
        desc = st.text_area("Description (tip: include a URL for audits / on-page tasks)")
        c1, c2, c3 = st.columns(3)
        agent = c1.selectbox("Assign to", [a["id"] for a in AGENTS], format_func=LABEL.get)
        prio = c2.selectbox("Priority", PRIORITIES, index=1)
        due = c3.date_input("Deadline", value=date.today())
        if st.form_submit_button("Assign"):
            if not title.strip():
                st.error("Title is required")
            else:
                tid = service.create_task(title, desc, agent, prio, str(due))
                st.success(f"Task {tid} created, logged in the ledger, and queued for {AGENT_BY_ID[agent]['name']}.")

# ---------------- B) Board ----------------
elif page == "Live Task Board":
    st.header("Live Task Board")

    @st.fragment(run_every=3)
    def board():
        df = df_tasks()
        if df.empty:
            st.info("No tasks yet. Assign one first.")
            return
        c1, c2, c3, c4 = st.columns(4)
        emp = c1.multiselect("Employee", sorted(df["Employee"].unique()))
        stat = c2.multiselect("Status", STATUSES)
        pri = c3.multiselect("Priority", PRIORITIES)
        dr = c4.date_input("Created between", value=(), key="dr")
        if emp: df = df[df["Employee"].isin(emp)]
        if stat: df = df[df["status"].isin(stat)]
        if pri: df = df[df["priority"].isin(pri)]
        if len(dr) == 2:
            d = pd.to_datetime(df["created_at"]).dt.date
            df = df[(d >= dr[0]) & (d <= dr[1])]
        st.dataframe(df[["id", "Employee", "title", "priority", "status", "deadline", "created_at", "completed_at"]],
                     use_container_width=True, hide_index=True)
        ids = list(df["id"])
        pre = st.query_params.get("task")
        pick = st.selectbox("Open task details", ids, index=ids.index(pre) if pre in ids else 0) if ids else None
        if pick:
            t = db.get_task(pick)
            st.subheader(f"{t['id']} - {t['title']}")
            st.write(f"**Employee:** {LABEL[t['agent']]} | **Status:** {t['status']} | **Priority:** {t['priority']} | "
                     f"**Deadline:** {t['deadline']}")
            st.write(f"**Created:** {t['created_at']} | **Started:** {t['started_at']} | **Completed:** {t['completed_at']}")
            st.write(f"**Description:** {t['description']}")
            if t["blocked_reason"]: st.error(f"Blocked: {t['blocked_reason']}")
            if t["output"]: st.markdown(t["output"])

    board()

# ---------------- C) Reports ----------------
elif page == "Reports":
    st.header("Reports")
    period = st.radio("Period", ["day", "week"], horizontal=True, format_func=lambda p: "Daily" if p == "day" else "Weekly (7 days)")
    since = metrics.start_of(period)
    sm, stats = metrics.summary(since), pd.DataFrame(metrics.agent_stats(since))
    c = st.columns(5)
    for col, (k, lab) in zip(c, [("total", "Total"), ("running", "Running"), ("queued", "Queued"), ("blocked", "Blocked"), ("completed_period", "Completed (period)")]):
        col.metric(lab, sm[k])
    st.subheader("Per-employee report")
    show = stats.drop(columns=["id"])
    st.dataframe(show, use_container_width=True, hide_index=True)
    ch1, ch2 = st.columns(2)
    ch1.caption("Tasks completed in period")
    ch1.bar_chart(stats.set_index("Employee")["Completed (period)"])
    ch2.caption("Pending tasks")
    ch2.bar_chart(stats.set_index("Employee")["Pending"])
    st.subheader("SEO-specific KPIs")
    kp = {a["id"]: metrics.completed_since(a["id"], since) for a in AGENTS}
    k = st.columns(4)
    k[0].metric("Posts created", sum(t["units"] for t in kp["content"]))
    k[1].metric("Technical audits", len(kp["audit"]))
    k[2].metric("Keyword sets", len(kp["keyword"]))
    k[3].metric("Outreach drafts", sum(t["units"] for t in kp["links"]))
    posts = [{"Task": t["id"], "Title": t["title"], "Posts": t["units"], "Time": t["completed_at"]} for t in kp["content"]]
    if posts:
        st.dataframe(pd.DataFrame(posts), use_container_width=True, hide_index=True)
    st.subheader("Export")
    csv = show.to_csv(index=False).encode()
    st.download_button("Download CSV", csv, f"agency_report_{period}.csv", "text/csv")
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page(); pdf.set_font("Helvetica", size=11)
    pdf.cell(0, 8, f"RankPilot SEO Agency - {period} report {now():%Y-%m-%d}", ln=1)
    pdf.cell(0, 8, "Tasks: " + ", ".join(f"{k}={v}" for k, v in sm.items()), ln=1)
    for r in show.itertuples(index=False):
        pdf.cell(0, 7, f"{r[0]}: completed {r[3]}, pending {r[4]}, blocked {r[5]}, avg {r[6]} min, output {r[7]} {r[8]}", ln=1)
    st.download_button("Download PDF", bytes(pdf.output()), f"agency_report_{period}.pdf", "application/pdf")

# ---------------- D) Chat ----------------
elif page == "Chat":
    st.header("Chat")
    who = st.selectbox("Talk to", [a["id"] for a in AGENTS], format_func=LABEL.get)
    thread = who
    for m in db.get_messages(thread):
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
    if msg := st.chat_input(f"Message {AGENT_BY_ID[who]['name']}..."):
        chat.reply(thread, msg)
        st.rerun()

# ---------------- E) Employees ----------------
else:
    st.header("Employees")

    @st.fragment(run_every=3)
    def cards():
        tasks, day = db.list_tasks(), metrics.start_of("day")
        for row in [AGENTS[:4], AGENTS[4:]]:
            cols = st.columns(4)
            for col, a in zip(cols, row):
                cur = [t for t in tasks if t["agent"] == a["id"] and t["status"] == "In Progress"]
                today = metrics.completed_since(a["id"], day)
                with col.container(border=True):
                    st.subheader(a["name"])
                    st.caption(a["title"])
                    st.write("🟢 **active**" if cur else "⚪ **idle**")
                    st.write(f"Current task: {cur[0]['title'] if cur else '-'}")
                    st.write(f"Today's output: **{sum(t['units'] for t in today)}** {a['kpi_label']}")

    cards()
