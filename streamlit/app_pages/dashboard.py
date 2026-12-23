import json

import pandas as pd
import streamlit as st

from common import (
    call_agent_tool,
    fmt_usd,
    insights_panel,
    load_agent_output,
    load_invoices,
    page_header,
)

df = load_invoices()
open_df = df[df["IS_OPEN"]]
high = open_df[open_df["RISK_LEVEL"] == "High"]
due3 = open_df[open_df["FLAG_DUE_SOON"]]
delays = open_df[open_df["FLAG_APPROVAL_DELAY"]]

total_exp = open_df["AMOUNT_USD"].sum()
high_exp = high["AMOUNT_USD"].sum()
high_share = high_exp / total_exp if total_exp else 0

page_header(
    "Board briefing · Accounts payable",
    "Payment risk at a glance",
    f"{high_share:.0%} of open exposure ({fmt_usd(high_exp)}) sits in high risk invoices that need CFO attention.",
)

FLAGS = {
    "Approval delay": "FLAG_APPROVAL_DELAY",
    "PO mismatch": "FLAG_PO_MISMATCH",
    "High value": "FLAG_HIGH_VALUE",
    "Due within 3 days": "FLAG_DUE_SOON",
    "On hold": "FLAG_ON_HOLD",
}
USD = st.column_config.NumberColumn("Amount", format="$%,.0f")
RISK = st.column_config.ProgressColumn("Risk score", min_value=0, max_value=145, format="%d")


def tool_text(text: str) -> None:
    """Render procedure output; escape $ so Markdown does not treat amounts as LaTeX."""
    st.markdown((text or "No result returned.").replace("$", "\\$"))


def agent_intro(step: str, role: str, tool: str, writes: str) -> None:
    st.markdown(f":blue-badge[{step}] {role}")
    st.caption(f"Tool: `{tool}` · Output: {writes}")


def invoice_picker(key: str) -> str:
    options = high.sort_values(["RISK_SCORE", "AMOUNT_USD"], ascending=False)["INVOICE_ID"].tolist()
    options += sorted(set(df["INVOICE_ID"]) - set(options))
    return st.selectbox("Invoice (high risk first)", options, key=key)


tabs = st.tabs(
    [
        ":material/insights: Overview",
        ":material/hub: Orchestrator",
        ":material/search: Detector",
        ":material/psychology: Analyst",
        ":material/lightbulb: Advisor",
        ":material/campaign: Escalation",
        ":material/summarize: Summary",
    ]
)

# ---------------- Overview (existing board briefing) ----------------
with tabs[0]:
    drivers = pd.DataFrame(
        {
            "Driver": list(FLAGS),
            "Invoices": [int(open_df[c].sum()) for c in FLAGS.values()],
            "Exposure USD": [open_df.loc[open_df[c], "AMOUNT_USD"].sum() for c in FLAGS.values()],
        }
    ).sort_values("Exposure USD", ascending=False)
    vend = (
        high.groupby("VENDOR_NAME", as_index=False)["AMOUNT_USD"].sum()
        .sort_values("AMOUNT_USD", ascending=False)
    )

    insights = []
    if len(drivers):
        top = drivers.iloc[0]
        insights.append(("trending_up", f"**{top['Driver']}** is the largest risk driver: "
                                        f"{top['Invoices']} invoices, {fmt_usd(top['Exposure USD'])} exposed."))
    if len(vend):
        v = vend.iloc[0]
        share = v["AMOUNT_USD"] / high_exp if high_exp else 0
        insights.append(("domain", f"**{v['VENDOR_NAME']}** accounts for {share:.0%} of high risk exposure."))
    if len(due3):
        insights.append(("schedule", f"**{len(due3)} invoices** ({fmt_usd(due3['AMOUNT_USD'].sum())}) fall due "
                                     "within 3 days; prioritize approvals to avoid late payment."))
    if len(delays):
        insights.append(("hourglass_top", f"**{len(delays)} invoices** have waited more than 7 days for approval."))
    insights_panel(insights)

    cols = st.columns(4)
    cols[0].metric("Total open exposure", fmt_usd(total_exp), border=True, help=f"{len(open_df)} open invoices")
    cols[1].metric("High risk exposure", fmt_usd(high_exp), border=True,
                   help=f"{len(high)} high risk invoices (score 80+)")
    cols[2].metric("Due within 3 days", f"{len(due3)}", border=True, help=f"{fmt_usd(due3['AMOUNT_USD'].sum())} due")
    cols[3].metric("Approval bottlenecks", f"{len(delays)}", border=True,
                   help="Open invoices pending approval more than 7 days")

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader("Exposure concentrates in the high risk tier")
            by_level = (
                open_df.groupby("RISK_LEVEL", as_index=False)["AMOUNT_USD"].sum()
                .set_index("RISK_LEVEL").reindex(["High", "Medium", "Low"]).fillna(0)
            )
            st.bar_chart(by_level, y="AMOUNT_USD", y_label="Open exposure (USD)", x_label="Risk level")

    with right:
        with st.container(border=True):
            st.subheader("What is driving the risk")
            st.dataframe(
                drivers, hide_index=True,
                column_config={
                    "Exposure USD": st.column_config.ProgressColumn(
                        "Exposure", format="$%,.0f", min_value=0, max_value=float(drivers["Exposure USD"].max() or 1)
                    ),
                },
            )

    with st.container(border=True):
        st.subheader(":material/priority_high: Escalate these high risk invoices first")
        st.dataframe(
            high.sort_values(["RISK_SCORE", "AMOUNT_USD"], ascending=False)[
                ["INVOICE_ID", "VENDOR_NAME", "AMOUNT_USD", "RISK_SCORE", "ROOT_CAUSE", "DAYS_PENDING", "DUE_IN_DAYS", "APPROVER"]
            ],
            hide_index=True,
            column_config={
                "INVOICE_ID": "Invoice",
                "VENDOR_NAME": "Vendor",
                "AMOUNT_USD": USD,
                "RISK_SCORE": RISK,
                "ROOT_CAUSE": "Root cause",
                "DAYS_PENDING": "Days pending",
                "DUE_IN_DAYS": "Due in (days)",
                "APPROVER": "Approver",
            },
        )

    with st.container(border=True):
        st.subheader("A few vendors hold most high risk exposure")
        st.bar_chart(vend.set_index("VENDOR_NAME"), y="AMOUNT_USD", y_label="High risk exposure (USD)",
                     x_label="Vendor", horizontal=True)

# ---------------- Orchestrator: flow of the agent team ----------------
with tabs[1]:
    agent_intro("Route", "The CFO copilot sends each question to the right specialist agents.",
                "agent_router", "answers on the AI copilot page")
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
    routed = [m for m in st.session_state.get("messages", []) if m.get("routes")]
    with st.container(border=True):
        st.subheader("Latest copilot routing")
        if routed:
            st.markdown(f"Last answer was handled by **{len(routed[-1]['routes'])}** agent call(s):")
            for r in routed[-1]["routes"]:
                st.markdown(f"- {r}")
        else:
            st.caption("Ask a question on the AI copilot page to see which agents the orchestrator routes to.")

# ---------------- Detector ----------------
with tabs[2]:
    agent_intro("Monitor + Detect",
                "Builds the high-risk queue: open invoices with risk score ≥ 80, due in ≤ 3 days, or approval pending > 7 days.",
                "DETECT_HIGH_RISK_QUEUE()", "GOLD.HIGH_RISK_QUEUE")
    if st.button("Run Detector now", icon=":material/play_arrow:", key="run_detector"):
        with st.spinner("Detector is rebuilding the queue..."):
            call_agent_tool("detector")
    queue = load_agent_output("queue")
    if queue.empty:
        st.info("The queue is empty. Run the Detector to build it.", icon=":material/info:")
    else:
        cols = st.columns(4)
        cols[0].metric("Queue size", f"{len(queue)}", border=True)
        cols[1].metric("Queue exposure", fmt_usd(float(queue["AMOUNT_USD"].sum())), border=True)
        cols[2].metric("High risk in queue", f"{int((queue['RISK_LEVEL'] == 'High').sum())}", border=True)
        cols[3].metric("Last run", pd.to_datetime(queue["DETECTED_AT"].max()).strftime("%b %d, %H:%M"), border=True)
        st.dataframe(
            queue[["INVOICE_ID", "VENDOR_NAME", "AMOUNT_USD", "RISK_SCORE", "RISK_LEVEL", "DETECTION_REASON", "APPROVER"]],
            hide_index=True,
            column_config={"INVOICE_ID": "Invoice", "VENDOR_NAME": "Vendor", "AMOUNT_USD": USD, "RISK_SCORE": RISK,
                           "RISK_LEVEL": "Level", "DETECTION_REASON": "Why it was flagged", "APPROVER": "Approver"},
        )

# ---------------- Analyst ----------------
with tabs[3]:
    agent_intro("Explain", "Explains rule by rule why an invoice is risky, with exact figures and points.",
                "EXPLAIN_INVOICE(invoice_id)", "read-only explanation")
    with st.container(horizontal=True, vertical_alignment="bottom"):
        inv = invoice_picker("analyst_invoice")
        if st.button("Explain", icon=":material/psychology:", key="run_analyst", type="primary"):
            st.session_state.analyst_result = (inv, call_agent_tool("analyst", inv))
    if "analyst_result" in st.session_state:
        with st.container(border=True):
            st.subheader(f"Analyst result · {st.session_state.analyst_result[0]}")
            tool_text(st.session_state.analyst_result[1])
    with st.container(border=True):
        st.subheader("Root causes across open invoices")
        st.dataframe(
            pd.DataFrame({"Driver": list(FLAGS), "Invoices": [int(open_df[c].sum()) for c in FLAGS.values()],
                          "Exposure": [open_df.loc[open_df[c], "AMOUNT_USD"].sum() for c in FLAGS.values()]})
            .sort_values("Invoices", ascending=False),
            hide_index=True, column_config={"Exposure": st.column_config.NumberColumn(format="$%,.0f")},
        )

# ---------------- Advisor ----------------
with tabs[4]:
    agent_intro("Recommend", "Recommends remediation steps for each triggered rule. Advice only; nothing is changed.",
                "RECOMMEND_ACTIONS(invoice_id)", "read-only recommendations")
    with st.container(horizontal=True, vertical_alignment="bottom"):
        inv = invoice_picker("advisor_invoice")
        if st.button("Recommend actions", icon=":material/lightbulb:", key="run_advisor", type="primary"):
            st.session_state.advisor_result = (inv, call_agent_tool("advisor", inv))
    if "advisor_result" in st.session_state:
        with st.container(border=True):
            st.subheader(f"Advisor result · {st.session_state.advisor_result[0]}")
            tool_text(st.session_state.advisor_result[1])
    with st.container(border=True):
        st.subheader("Recommended action by open invoice")
        st.dataframe(
            open_df.groupby("RECOMMENDED_ACTION", as_index=False)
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
            raw = call_agent_tool("escalation", "ALL")
        if not raw.startswith("{"):
            st.warning(raw, icon=":material/warning:")
    esc = load_agent_output("escalations")
    if esc.empty:
        st.info("No escalations logged yet. Run the Detector first, then escalate delayed approvals.",
                icon=":material/info:")
    else:
        latest = esc[esc["ESCALATION_DATE"] == esc["ESCALATION_DATE"].max()]
        cols = st.columns(4)
        cols[0].metric("Escalations (latest day)", f"{len(latest)}", border=True)
        for col, (lvl, who) in zip(cols[1:], [("L3", "CFO"), ("L2", "Finance Director"), ("L1", "Delegate")]):
            col.metric(f"{lvl} · {who}", f"{int((latest['ESCALATION_LEVEL'] == lvl).sum())}", border=True)
        st.dataframe(
            latest[["INVOICE_ID", "VENDOR_NAME", "AMOUNT_USD", "APPROVER", "DAYS_PENDING", "ESCALATION_LEVEL",
                    "ESCALATE_TO", "STATUS"]],
            hide_index=True,
            column_config={"INVOICE_ID": "Invoice", "VENDOR_NAME": "Vendor", "AMOUNT_USD": USD, "APPROVER": "Approver",
                           "DAYS_PENDING": "Days pending", "ESCALATION_LEVEL": "Tier", "ESCALATE_TO": "Escalated to",
                           "STATUS": "Status"},
        )

# ---------------- Summary ----------------
with tabs[6]:
    agent_intro("Summarize", "Writes the daily CFO briefing: KPIs computed exactly in SQL, narrative by AI.",
                "GENERATE_CFO_BRIEFING()", "GOLD.CFO_DAILY_BRIEFING")
    if st.button("Generate briefing now", icon=":material/summarize:", key="run_summary",
                 help="Runs AI_COMPLETE and stores a new briefing"):
        with st.spinner("Summary agent is writing the briefing..."):
            call_agent_tool("summary")
    briefs = load_agent_output("briefings")
    if briefs.empty:
        st.info("No briefing yet. Generate one, or wait for the daily 07:00 ET run.", icon=":material/info:")
    else:
        b = briefs.iloc[0]
        cols = st.columns(4)
        cols[0].metric("High risk invoices", f"{int(b['HIGH_RISK_INVOICES'])}", border=True)
        cols[1].metric("High risk exposure", fmt_usd(float(b["HIGH_RISK_EXPOSURE_USD"])), border=True)
        cols[2].metric("Open exposure", fmt_usd(float(b["OPEN_EXPOSURE_USD"])), border=True)
        cols[3].metric("Approval bottlenecks", f"{int(b['APPROVAL_BOTTLENECKS'])}", border=True)
        with st.container(border=True):
            st.subheader(f"Briefing · {pd.to_datetime(b['GENERATED_AT']).strftime('%b %d, %Y %H:%M')}")
            tool_text(b["BRIEFING_TEXT"])
        drivers_json = json.loads(b["TOP_DRIVERS"] or "[]")
        if drivers_json:
            st.dataframe(pd.DataFrame(drivers_json), hide_index=True,
                         column_config={"exposure_usd": st.column_config.NumberColumn("Exposure", format="$%,.0f")})
        with st.expander("Briefing history", icon=":material/history:"):
            st.dataframe(briefs[["BRIEFING_DATE", "GENERATED_AT", "HIGH_RISK_INVOICES", "HIGH_RISK_EXPOSURE_USD",
                                 "OPEN_EXPOSURE_USD"]], hide_index=True)
