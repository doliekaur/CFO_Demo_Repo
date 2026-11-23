import streamlit as st

from common import fmt_usd, load_invoices

st.title("Risk command center")

df = load_invoices()

with st.container(border=True):
    c1, c2, c3, c4 = st.columns(4)
    vendors = c1.multiselect("Vendor", sorted(df["VENDOR_NAME"].dropna().unique()))
    levels = c2.multiselect("Risk level", ["High", "Medium", "Low"], default=["High", "Medium"])
    tiers = c3.multiselect("Vendor risk tier", sorted(df["VENDOR_RISK_TIER"].dropna().unique()))
    approvers = c4.multiselect("Approver", sorted(df["APPROVER"].dropna().unique()))
    open_only = st.toggle("Open invoices only", value=True)

f = df
if vendors:
    f = f[f["VENDOR_NAME"].isin(vendors)]
if levels:
    f = f[f["RISK_LEVEL"].isin(levels)]
if tiers:
    f = f[f["VENDOR_RISK_TIER"].isin(tiers)]
if approvers:
    f = f[f["APPROVER"].isin(approvers)]
if open_only:
    f = f[f["IS_OPEN"]]

cols = st.columns(3)
cols[0].metric("Invoices", f"{len(f)}", border=True)
cols[1].metric("Exposure", fmt_usd(f["AMOUNT_USD"].sum()), border=True)
cols[2].metric("Average risk score", f"{f['RISK_SCORE'].mean():.0f}" if len(f) else "-", border=True)

st.dataframe(
    f.sort_values(["RISK_SCORE", "AMOUNT_USD"], ascending=False)[
        ["INVOICE_ID", "VENDOR_NAME", "VENDOR_RISK_TIER", "AMOUNT_USD", "STATUS", "APPROVER", "DAYS_PENDING",
         "MATCH_STATUS", "DUE_IN_DAYS", "RISK_SCORE", "RISK_LEVEL", "ROOT_CAUSE", "RECOMMENDED_ACTION"]
    ],
    hide_index=True,
    column_config={
        "AMOUNT_USD": st.column_config.NumberColumn("Amount", format="$%,.0f"),
        "RISK_SCORE": st.column_config.ProgressColumn("Risk score", min_value=0, max_value=145, format="%d"),
    },
)

with st.container(border=True):
    st.subheader("Approval delays by approver")
    appr = (
        f[f["FLAG_APPROVAL_DELAY"]].groupby("APPROVER", as_index=False)
        .agg(delayed_invoices=("INVOICE_ID", "count"), exposure_usd=("AMOUNT_USD", "sum"))
        .sort_values("delayed_invoices", ascending=False)
    )
    st.dataframe(appr, hide_index=True,
                 column_config={"exposure_usd": st.column_config.NumberColumn("Exposure", format="$%,.0f")})
