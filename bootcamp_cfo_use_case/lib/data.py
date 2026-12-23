import os

import pandas as pd
import streamlit as st

RISK_VIEW = "CFO_AGENTIC_DM.GOLD.INVOICE_RISK_SCORED_VW"
RISK_ORDER = ["High", "Medium", "Low"]
FLAG_COLUMNS = {
    "FLAG_APPROVAL_DELAY": "Approval delay",
    "FLAG_PO_MISMATCH": "PO mismatch",
    "FLAG_HIGH_VALUE": "High value",
    "FLAG_DUE_SOON": "Due within 3 days",
    "FLAG_ON_HOLD": "On hold",
}


def conn():
    return st.connection(os.getenv("SNOWFLAKE_DEFAULT_CONNECTION_NAME") or "default", type="snowflake")


@st.cache_data(ttl=600, show_spinner="Loading invoices from Snowflake...")
def invoices() -> pd.DataFrame:
    df = conn().query(f"SELECT * FROM {RISK_VIEW}", ttl=0)
    df.columns = [c.upper() for c in df.columns]
    for col in ("AMOUNT_USD", "PO_VARIANCE_USD", "RISK_SCORE"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ["IS_OPEN", *FLAG_COLUMNS]:
        if col in df:
            df[col] = df[col].fillna(False).astype(bool)
    return df


def open_invoices() -> pd.DataFrame:
    df = invoices()
    return df[df["IS_OPEN"]]


def money(v: float) -> str:
    if abs(v) >= 1e6:
        return f"${v / 1e6:,.2f}M"
    if abs(v) >= 1e3:
        return f"${v / 1e3:,.1f}K"
    return f"${v:,.0f}"


INVOICE_COLUMNS = {
    "INVOICE_ID": "Invoice",
    "VENDOR_NAME": "Vendor",
    "AMOUNT_USD": st.column_config.NumberColumn("Amount", format="$%,.0f"),
    "RISK_SCORE": st.column_config.ProgressColumn("Risk score", min_value=0, max_value=145, format="%d"),
    "RISK_LEVEL": "Risk",
    "ROOT_CAUSE": "Root cause",
    "RECOMMENDED_ACTION": "Recommended action",
    "APPROVER": "Approver",
    "DAYS_PENDING": "Days pending",
    "DUE_IN_DAYS": "Due in (days)",
    "MATCH_STATUS": "PO match",
    "STATUS": "Status",
}
