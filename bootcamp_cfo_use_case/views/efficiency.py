import time

import pandas as pd
import streamlit as st

from lib.agent import AGENT, ask
from lib.data import open_invoices

SINGLE_AGENTS = {
    "Summary agent": "CFO_AGENTIC_DM.AGENTS.SUMMARY_AGENT",
    "Detector agent": "CFO_AGENTIC_DM.AGENTS.DETECTOR_AGENT",
    "Analyst agent": "CFO_AGENTIC_DM.AGENTS.ANALYST_AGENT",
    "Advisor agent": "CFO_AGENTIC_DM.AGENTS.ADVISOR_AGENT",
}
APPROACHES = ["Manual", "Single agent", "Multi agent"]

df = open_invoices()
n_invoices = len(df)

st.title("Agent efficiency")
st.caption("Manual review vs a single Cortex agent vs the multi-agent orchestrator.")

# ---------------------------------------------------------------- modeled comparison
with st.expander("Assumptions (adjust to your team)", icon=":material/tune:", expanded=False):
    a1, a2, a3 = st.columns(3)
    with a1:
        st.markdown("**Manual**")
        man_min = st.slider("Analyst minutes per invoice", 1, 30, 8)
        man_report = st.slider("Minutes to write CFO report", 30, 480, 180)
        man_cov = st.slider("Risk signals checked (of 5)", 1, 5, 3, key="man_cov")
    with a2:
        st.markdown("**Single agent**")
        sa_min = st.slider("Human review minutes per invoice", 0.5, 10.0, 3.0, 0.5)
        sa_report = st.slider("Minutes to finalize report", 5, 120, 45)
        sa_cov = st.slider("Risk signals checked (of 5)", 1, 5, 4, key="sa_cov")
    with a3:
        st.markdown("**Multi agent**")
        ma_min = st.slider("Human review minutes per invoice ", 0.1, 5.0, 1.5, 0.1)
        ma_report = st.slider("Minutes to finalize report ", 1, 60, 10)
        ma_cov = st.slider("Risk signals checked (of 5)", 1, 5, 5, key="ma_cov")
    rate = st.number_input("Loaded cost per analyst hour (USD)", 20, 300, 85)

model = pd.DataFrame(
    {
        "Approach": APPROACHES,
        "Review hours": [n_invoices * m / 60 for m in (man_min, sa_min, ma_min)],
        "Report hours": [r / 60 for r in (man_report, sa_report, ma_report)],
        "Coverage": [c / 5 for c in (man_cov, sa_cov, ma_cov)],
    }
)
model["Total hours"] = model["Review hours"] + model["Report hours"]
model["Cost USD"] = model["Total hours"] * rate
model["Saving vs manual"] = 1 - model["Total hours"] / model.loc[0, "Total hours"]

st.subheader(f"Modeled effort for today's {n_invoices} open invoices")
m = model.set_index("Approach")
with st.container(horizontal=True):
    for name in APPROACHES:
        st.metric(
            name, f"{m.loc[name, 'Total hours']:.1f} h",
            None if name == "Manual" else f"-{m.loc[name, 'Saving vs manual']:.0%} vs manual",
            delta_color="inverse" if name == "Manual" else "normal", border=True,
        )

left, right = st.columns(2)
with left.container(border=True):
    st.markdown("**Hours by activity**")
    hours = model.melt("Approach", ["Review hours", "Report hours"], var_name="Activity", value_name="Hours")
    st.bar_chart(hours, x="Approach", y="Hours", color="Activity", stack=True, sort=False)
with right.container(border=True):
    st.markdown("**Cost and risk-signal coverage**")
    st.dataframe(
        model[["Approach", "Total hours", "Cost USD", "Coverage", "Saving vs manual"]],
        hide_index=True,
        column_config={
            "Total hours": st.column_config.NumberColumn(format="%.1f"),
            "Cost USD": st.column_config.NumberColumn("Cost", format="$%,.0f"),
            "Coverage": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
            "Saving vs manual": st.column_config.NumberColumn(format="percent"),
        },
    )
st.caption("Modeled figures come from the assumptions above, not measured history.")

# ---------------------------------------------------------------- live benchmark
st.subheader("Live benchmark: single agent vs multi agent")
with st.form("bench"):
    q = st.text_input("Question", "Which invoices should I worry about today, why, and what should we do?")
    single = st.selectbox("Single agent to compare", list(SINGLE_AGENTS))
    go = st.form_submit_button("Run both agents", icon=":material/play_arrow:")

if go:
    results = []
    for label, fqn in [(single, SINGLE_AGENTS[single]), ("Multi-agent orchestrator", AGENT)]:
        with st.spinner(f"Running {label}..."):
            start = time.perf_counter()
            try:
                answer, steps = ask([{"role": "user", "content": q}], agent=fqn)
            except Exception as exc:
                answer, steps = f":red[Failed: {exc}]", []
            results.append({"label": label, "secs": time.perf_counter() - start, "answer": answer, "steps": steps})
    st.session_state.bench = results

if bench := st.session_state.get("bench"):
    with st.container(horizontal=True):
        for r in bench:
            st.metric(r["label"], f"{r['secs']:.1f} s", f"{len(r['steps'])} tool/agent calls",
                      delta_color="off", border=True)
    cols = st.columns(len(bench))
    for col, r in zip(cols, bench):
        with col.container(border=True, height=420):
            st.markdown(f"**{r['label']}**")
            if r["steps"]:
                st.caption("Used: " + ", ".join(r["steps"]))
            st.markdown(r["answer"] or "_No answer returned._")
