import json

import pandas as pd
import streamlit as st

from lib.data import conn

AGENT = "CFO_AGENTIC_DM.AGENTS.CFO_ORCHESTRATOR_AGENT"


def ask(history: list[dict], agent: str = AGENT) -> tuple[str, list[str]]:
    """Send the chat history to a Cortex agent; return (answer, agents/tools used)."""
    payload = json.dumps(
        {"messages": [{"role": m["role"], "content": [{"type": "text", "text": m["content"]}]} for m in history]}
    )
    row = (
        conn()
        .session()
        .sql("SELECT SNOWFLAKE.CORTEX.DATA_AGENT_RUN(?, ?)", params=[agent, payload])
        .collect()[0][0]
    )
    response = json.loads(row)

    answer, steps = [], []
    for part in response.get("content", []):
        if part.get("type") == "text":
            answer.append(part.get("text", ""))
        elif part.get("type") == "tool_use":
            tool = part.get("tool_use", {})
            args = tool.get("input") or {}
            steps.append(args.get("display_name") or tool.get("name", "tool"))
    return "\n\n".join(a for a in answer if a), steps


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


@st.cache_data(ttl=60, show_spinner=False)
def agent_output(name: str) -> pd.DataFrame:
    df = conn().query(AGENT_OUTPUTS[name], ttl=0)
    df.columns = [c.upper() for c in df.columns]
    return df


def run_tool(agent: str, *args: str) -> str:
    """Run a specialist agent's procedure tool (bound parameters) and refresh cached outputs."""
    result = conn().session().sql(AGENT_TOOLS[agent], params=list(args) or None).collect()[0][0]
    agent_output.clear()
    return result
