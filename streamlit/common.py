import json
import os

import pandas as pd
import streamlit as st

SEMANTIC_VIEW = "CFO_AGENTIC_DM.SEMANTIC.INVOICE_RISK_SV"
ORCHESTRATOR = "CFO_AGENTIC_DM.AGENTS.CFO_ORCHESTRATOR_AGENT"


def get_conn():
    return st.connection(
        os.getenv("SNOWFLAKE_DEFAULT_CONNECTION_NAME") or "default", type="snowflake"
    )


@st.cache_data(ttl=300)
def load_invoices() -> pd.DataFrame:
    # One row per invoice from the semantic layer. Facts are listed under DIMENSIONS because
    # SEMANTIC_VIEW() does not allow FACTS together with DIMENSIONS; INVOICE_ID keeps rows unique.
    df = get_conn().query(
        f"""
        SELECT * FROM SEMANTIC_VIEW({SEMANTIC_VIEW}
          DIMENSIONS invoices.invoice_id, vendors.vendor_name, vendors.vendor_risk_tier, invoices.amount_usd,
                     invoices.status, invoices.is_open, invoices.approver, invoices.approval_status,
                     invoices.days_pending, invoices.match_status, invoices.po_number, invoices.po_variance_usd,
                     invoices.due_in_days, invoices.due_bucket, invoices.risk_score, invoices.risk_level,
                     invoices.root_cause, invoices.recommended_action, invoices.flag_approval_delay,
                     invoices.flag_due_soon, invoices.flag_high_value, invoices.flag_po_mismatch,
                     invoices.flag_on_hold)
        """,
        ttl=0,
    )
    df.columns = [c.upper() for c in df.columns]
    df["AMOUNT_USD"] = df["AMOUNT_USD"].astype(float)
    return df


# Agent output tables (GOLD) and tool procedures (AGENTS); identifiers are fixed, never user input.
AGENT_OUTPUTS = {
    "queue": "SELECT * FROM CFO_AGENTIC_DM.GOLD.HIGH_RISK_QUEUE ORDER BY RISK_SCORE DESC, AMOUNT_USD DESC",
    "escalations": "SELECT * FROM CFO_AGENTIC_DM.GOLD.APPROVAL_ESCALATIONS ORDER BY ESCALATED_AT DESC",
    "briefings": "SELECT * FROM CFO_AGENTIC_DM.GOLD.CFO_DAILY_BRIEFING ORDER BY GENERATED_AT DESC",
}
AGENT_TOOLS = {
    "detector": "CALL CFO_AGENTIC_DM.AGENTS.DETECT_HIGH_RISK_QUEUE()",
    "analyst": "CALL CFO_AGENTIC_DM.AGENTS.EXPLAIN_INVOICE(?)",
    "advisor": "CALL CFO_AGENTIC_DM.AGENTS.RECOMMEND_ACTIONS(?)",
    "escalation": "CALL CFO_AGENTIC_DM.AGENTS.ESCALATE_APPROVALS(?)",
    "summary": "CALL CFO_AGENTIC_DM.AGENTS.GENERATE_CFO_BRIEFING()",
}


@st.cache_data(ttl=60)
def load_agent_output(name: str) -> pd.DataFrame:
    df = get_conn().query(AGENT_OUTPUTS[name], ttl=0)
    df.columns = [c.upper() for c in df.columns]
    return df


def call_agent_tool(agent: str, *args: str) -> str:
    """Run a specialist agent's procedure tool (bound parameters) and refresh cached outputs."""
    result = get_conn().session().sql(AGENT_TOOLS[agent], params=list(args) or None).collect()[0][0]
    load_agent_output.clear()
    return result


def fmt_usd(value: float) -> str:
    if abs(value) >= 1_000_000:
        return f"${value / 1_000_000:,.2f}M"
    if abs(value) >= 1_000:
        return f"${value / 1_000:,.0f}K"
    return f"${value:,.0f}"


def page_header(eyebrow: str, title: str, subtitle: str) -> None:
    """Boardroom-style header: eyebrow label, serif headline, one-line takeaway."""
    st.caption(f":blue[**{eyebrow.upper()}**]")
    st.title(title)
    st.markdown(f":gray[{subtitle}]")


def insights_panel(items: list[tuple[str, str]]) -> None:
    """Fabric-style AI insights card. items: (material icon name, markdown text)."""
    with st.container(border=True):
        st.markdown(":blue-badge[:material/auto_awesome: AI insights] :gray[Generated from live Snowflake data]")
        for icon, text in items:
            st.markdown(f":material/{icon}: {text}")


def run_agent(messages: list[dict]) -> dict:
    """Call the orchestrator agent via DATA_AGENT_RUN with the full conversation."""
    body = json.dumps(
        {
            "messages": [
                {"role": m["role"], "content": [{"type": "text", "text": m["content"]}]}
                for m in messages
            ]
        }
    )
    # Snowpark qmark binding works in both SiS and local runs (SiS cursors reject %s).
    raw = (
        get_conn()
        .session()
        .sql("SELECT SNOWFLAKE.CORTEX.DATA_AGENT_RUN(?, ?)", params=[ORCHESTRATOR, body])
        .collect()[0][0]
    )
    return json.loads(raw)


def parse_agent_response(resp: dict) -> tuple[str, list[str]]:
    """Return final answer text and the list of specialist agents that were routed to."""
    texts, routes = [], []
    for item in resp.get("content", []):
        kind = item.get("type")
        if kind == "text":
            texts.append(item.get("text", ""))
        elif kind == "tool_use":
            tool = item.get("tool_use", {})
            inp = tool.get("input", {}) or {}
            if tool.get("name") == "agent_router" and inp.get("display_name"):
                routes.append(f"{inp['display_name']}: {inp.get('query', '')}")
            else:
                routes.append(tool.get("name", "tool"))
    return "\n\n".join(t for t in texts if t), routes
