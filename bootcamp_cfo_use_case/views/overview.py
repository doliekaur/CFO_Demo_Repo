import json

import pandas as pd
import streamlit as st

from lib.agent import agent_output, run_tool
from lib.data import FLAG_COLUMNS, INVOICE_COLUMNS, RISK_ORDER, invoices, money, open_invoices

df = open_invoices()
high = df[df["RISK_LEVEL"] == "High"]
due_soon = df[df["FLAG_DUE_SOON"]]
delayed = df[df["FLAG_APPROVAL_DELAY"]]
exposure = df["AMOUNT_USD"].sum()
high_exposure = high["AMOUNT_USD"].sum()

st.title("CFO overview")
st.caption("Open accounts payable invoices, scored for payment risk, and the Cortex agents that act on them.")


def tool_text(text: str) -> None:
    """Render procedure output; escape $ so Markdown does not treat amounts as LaTeX."""
    st.markdown((text or "No result returned.").replace("$", "\\$"))


def agent_intro(step: str, role: str, tool: str, output: str) -> None:
    st.markdown(f":blue-badge[{step}] {role}")
    st.caption(f"Tool: `{tool}` · Output: {output}")


def invoice_picker(key: str) -> str:
    ranked = high.sort_values(["RISK_SCORE", "AMOUNT_USD"], ascending=False)["INVOICE_ID"].tolist()
    return st.selectbox("Invoice (high risk first)", ranked + sorted(set(invoices()["INVOICE_ID"]) - set(ranked)), key=key)


tabs = st.tabs(
    [
        ":material/space_dashboard: Overview",
        ":material/hub: Agent flow",
        ":material/search: Detector",
        ":material/psychology: Analyst",
        ":material/lightbulb: Advisor",
        ":material/campaign: Escalation",
        ":material/summarize: Summary",
    ]
)

# ---------------- Overview ----------------
with tabs[0]:
    with st.container(horizontal=True):
        st.metric("Open exposure", money(exposure), f"{len(df)} invoices", delta_color="off", border=True)
        st.metric("High risk exposure", money(high_exposure),
                  f"{high_exposure / exposure:.0%} of open" if exposure else None, delta_color="off", border=True)
        st.metric("Due within 3 days", len(due_soon), money(due_soon["AMOUNT_USD"].sum()), delta_color="off", border=True)
        st.metric("Approvals > 7 days", len(delayed), money(delayed["AMOUNT_USD"].sum()), delta_color="off", border=True)

    left, right = st.columns([1, 1.3])
    with left.container(border=True):
        st.subheader("Exposure by risk level")
        by_level = df.groupby("RISK_LEVEL")["AMOUNT_USD"].sum().reindex(RISK_ORDER).fillna(0).rename("Exposure (USD)")
        st.bar_chart(by_level, x_label="Risk level", y_label="Exposure (USD)")

    with right.container(border=True):
        st.subheader("Risk drivers")
        drivers = pd.DataFrame(
            [
                {"Driver": label, "Invoices": int(df[col].sum()), "Exposure": df.loc[df[col], "AMOUNT_USD"].sum()}
                for col, label in FLAG_COLUMNS.items()
            ]
        ).sort_values("Exposure", ascending=False)
        st.dataframe(
            drivers,
            hide_index=True,
            column_config={
                "Exposure": st.column_config.ProgressColumn(
                    "Exposure", format="$%,.0f", min_value=0, max_value=float(drivers["Exposure"].max() or 1)
                )
            },
        )

    with st.container(border=True):
        st.subheader(":material/warning: Top 10 invoices needing CFO attention")
        top = df.sort_values(["RISK_SCORE", "AMOUNT_USD"], ascending=False).head(10)
        cols = ["INVOICE_ID", "VENDOR_NAME", "AMOUNT_USD", "RISK_SCORE", "ROOT_CAUSE", "RECOMMENDED_ACTION", "DUE_IN_DAYS"]
        st.dataframe(top[cols], hide_index=True, column_config=INVOICE_COLUMNS)

# ---------------- Agent flow (orchestrator) ----------------
with tabs[1]:
    agent_intro("Route", "The CFO orchestrator sends each question to the right specialist agents.",
                "agent_router", "answers on the CFO assistant page")
    with st.container(border=True):
        st.subheader("How the agents work together")
        st.graphviz_chart(
            """
            digraph {
              rankdir=LR; node [shape=box, style="rounded,filled", fillcolor="#EAF2FB", color="#1C3A55", fontname="Helvetica"];
              Q [label="CFO question", shape=oval, fillcolor="#FFFFFF"];
              O [label="Orchestrator\\n(CFO copilot)", fillcolor="#D6E6F7"];
              D [label="1. Detector\\nMonitor + Detect"];
              A [label="2. Analyst\\nExplain"]; V [label="2. Advisor\\nRecommend"]; E [label="2. Escalation\\nAct"];
              S [label="3. Summary\\nSummarize"];
              Q -> O -> D; D -> A; D -> V; D -> E; A -> S; V -> S; E -> S;
              { rank=same; A; V; E; }
            }
            """
        )
        st.caption("Stage 1 runs first (sequential) · Stage 2 agents run in parallel · Stage 3 runs last (sequential). "
                   "Daily task at 07:00 ET: Detector → Escalation → Summary.")
    st.table(
        pd.DataFrame(
            [
                ("Detector", "Which invoices are at risk, high-risk queue, due soon", "1 · sequential first"),
                ("Analyst", "Why an invoice is risky, root causes", "2 · parallel"),
                ("Advisor", "What actions to take (advice only)", "2 · parallel"),
                ("Escalation", "Escalate delayed approvals (on request)", "2 · parallel"),
                ("Summary", "CFO briefing and exposure headline", "3 · sequential last"),
            ],
            columns=["Specialist", "Handles", "Stage"],
        ).set_index("Specialist")
    )
    routed = [m for m in st.session_state.get("chat", []) if m.get("steps")]
    with st.container(border=True):
        st.subheader("Latest assistant routing")
        if routed:
            st.markdown("Last answer used: " + ", ".join(f"**{s}**" for s in routed[-1]["steps"]))
        else:
            st.caption("Ask a question on the CFO assistant page to see which agents the orchestrator routes to.")

# ---------------- Detector ----------------
with tabs[2]:
    agent_intro("Monitor + Detect",
                "Builds the high-risk queue: open invoices with risk score ≥ 80, due in ≤ 3 days, or approval pending > 7 days.",
                "DETECT_HIGH_RISK_QUEUE()", "GOLD.HIGH_RISK_QUEUE")
    if st.button("Run Detector now", icon=":material/play_arrow:", key="run_detector"):
        with st.spinner("Detector is rebuilding the queue..."):
            run_tool("detector")
    queue = agent_output("queue")
    if queue.empty:
        st.info("The queue is empty. Run the Detector to build it.", icon=":material/info:")
    else:
        with st.container(horizontal=True):
            st.metric("Queue size", len(queue), border=True)
            st.metric("Queue exposure", money(float(queue["AMOUNT_USD"].sum())), border=True)
            st.metric("High risk in queue", int((queue["RISK_LEVEL"] == "High").sum()), border=True)
            st.metric("Last run", pd.to_datetime(queue["DETECTED_AT"].max()).strftime("%b %d, %H:%M"), border=True)
        st.dataframe(
            queue[["INVOICE_ID", "VENDOR_NAME", "AMOUNT_USD", "RISK_SCORE", "RISK_LEVEL", "DETECTION_REASON", "APPROVER"]],
            hide_index=True,
            column_config={**INVOICE_COLUMNS, "DETECTION_REASON": "Why it was flagged"},
        )

# ---------------- Analyst ----------------
with tabs[3]:
    agent_intro("Explain", "Explains rule by rule why an invoice is risky, with exact figures and points.",
                "EXPLAIN_INVOICE(invoice_id)", "read-only explanation")
    with st.container(horizontal=True, vertical_alignment="bottom"):
        inv = invoice_picker("analyst_invoice")
        if st.button("Explain", icon=":material/psychology:", key="run_analyst", type="primary"):
            st.session_state.analyst_result = (inv, run_tool("analyst", inv))
    if "analyst_result" in st.session_state:
        with st.container(border=True):
            st.subheader(f"Analyst result · {st.session_state.analyst_result[0]}")
            tool_text(st.session_state.analyst_result[1])
    with st.container(border=True):
        st.subheader("Root causes across open invoices")
        st.dataframe(
            pd.DataFrame(
                [{"Driver": label, "Invoices": int(df[col].sum()), "Exposure": df.loc[df[col], "AMOUNT_USD"].sum()}
                 for col, label in FLAG_COLUMNS.items()]
            ).sort_values("Invoices", ascending=False),
            hide_index=True, column_config={"Exposure": st.column_config.NumberColumn(format="$%,.0f")},
        )

# ---------------- Advisor ----------------
with tabs[4]:
    agent_intro("Recommend", "Recommends remediation steps for each triggered rule. Advice only; nothing is changed.",
                "RECOMMEND_ACTIONS(invoice_id)", "read-only recommendations")
    with st.container(horizontal=True, vertical_alignment="bottom"):
        inv = invoice_picker("advisor_invoice")
        if st.button("Recommend actions", icon=":material/lightbulb:", key="run_advisor", type="primary"):
            st.session_state.advisor_result = (inv, run_tool("advisor", inv))
    if "advisor_result" in st.session_state:
        with st.container(border=True):
            st.subheader(f"Advisor result · {st.session_state.advisor_result[0]}")
            tool_text(st.session_state.advisor_result[1])
    with st.container(border=True):
        st.subheader("Recommended action by open invoice")
        st.dataframe(
            df.groupby("RECOMMENDED_ACTION", as_index=False)
            .agg(Invoices=("INVOICE_ID", "count"), Exposure=("AMOUNT_USD", "sum"))
            .sort_values("Exposure", ascending=False),
            hide_index=True,
            column_config={"RECOMMENDED_ACTION": "Action", "Exposure": st.column_config.NumberColumn(format="$%,.0f")},
        )

# ---------------- Escalation ----------------
with tabs[5]:
    agent_intro("Act",
                "Escalates delayed approvals (open, pending > 7 days) to the approver's delegate (L1), "
                "Finance Director (L2) or CFO (L3). Uses the Detector's queue.",
                "ESCALATE_APPROVALS('ALL' | invoice_id)", "GOLD.APPROVAL_ESCALATIONS")
    if st.button("Escalate all delayed approvals", icon=":material/campaign:", key="run_escalation",
                 help="Logs today's escalations for delayed approvals in the high-risk queue"):
        with st.spinner("Escalation agent is routing approvals..."):
            raw = run_tool("escalation", "ALL")
        if not raw.startswith("{"):
            st.warning(raw, icon=":material/warning:")
    esc = agent_output("escalations")
    if esc.empty:
        st.info("No escalations logged yet. They are created by the daily 07:00 ET run, or with the button above.",
                icon=":material/info:")
    else:
        latest = esc[esc["ESCALATION_DATE"] == esc["ESCALATION_DATE"].max()]
        with st.container(horizontal=True):
            st.metric("Escalations (latest day)", len(latest), border=True)
            for lvl, who in [("L3", "CFO"), ("L2", "Finance Director"), ("L1", "Delegate")]:
                st.metric(f"{lvl} · {who}", int((latest["ESCALATION_LEVEL"] == lvl).sum()), border=True)
        st.dataframe(
            latest[["INVOICE_ID", "VENDOR_NAME", "AMOUNT_USD", "APPROVER", "DAYS_PENDING", "ESCALATION_LEVEL",
                    "ESCALATE_TO", "STATUS"]],
            hide_index=True,
            column_config={**INVOICE_COLUMNS, "ESCALATION_LEVEL": "Tier", "ESCALATE_TO": "Escalated to"},
        )

# ---------------- Summary ----------------
with tabs[6]:
    agent_intro("Summarize", "Writes the daily CFO briefing: KPIs computed exactly in SQL, narrative by AI.",
                "GENERATE_CFO_BRIEFING()", "GOLD.CFO_DAILY_BRIEFING")
    if st.button("Generate briefing now", icon=":material/summarize:", key="run_summary",
                 help="Runs AI_COMPLETE and stores a new briefing"):
        with st.spinner("Summary agent is writing the briefing..."):
            run_tool("summary")
    briefs = agent_output("briefings")
    if briefs.empty:
        st.info("No briefing yet. Generate one, or wait for the daily 07:00 ET run.", icon=":material/info:")
    else:
        b = briefs.iloc[0]
        with st.container(horizontal=True):
            st.metric("High risk invoices", int(b["HIGH_RISK_INVOICES"]), border=True)
            st.metric("High risk exposure", money(float(b["HIGH_RISK_EXPOSURE_USD"])), border=True)
            st.metric("Open exposure", money(float(b["OPEN_EXPOSURE_USD"])), border=True)
            st.metric("Approval bottlenecks", int(b["APPROVAL_BOTTLENECKS"]), border=True)
        with st.container(border=True):
            st.subheader(f"Briefing · {pd.to_datetime(b['GENERATED_AT']).strftime('%b %d, %Y %H:%M')}")
            tool_text(b["BRIEFING_TEXT"])
        top_drivers = json.loads(b["TOP_DRIVERS"] or "[]")
        if top_drivers:
            st.dataframe(pd.DataFrame(top_drivers), hide_index=True,
                         column_config={"exposure_usd": st.column_config.NumberColumn("Exposure", format="$%,.0f")})
        with st.expander("Briefing history", icon=":material/history:"):
            st.dataframe(briefs[["BRIEFING_DATE", "GENERATED_AT", "HIGH_RISK_INVOICES", "HIGH_RISK_EXPOSURE_USD",
                                 "OPEN_EXPOSURE_USD"]], hide_index=True)
