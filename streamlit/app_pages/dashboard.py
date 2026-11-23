import pandas as pd
import streamlit as st

from common import fmt_usd, load_invoices

st.title("CFO dashboard")
st.caption("Accounts Payable payment risk. Exposure = open (unpaid) invoice amount.")

df = load_invoices()
open_df = df[df["IS_OPEN"]]
high = open_df[open_df["RISK_LEVEL"] == "High"]
due3 = open_df[open_df["FLAG_DUE_SOON"]]
delays = open_df[open_df["FLAG_APPROVAL_DELAY"]]

cols = st.columns(4)
cols[0].metric("Total open exposure", fmt_usd(open_df["AMOUNT_USD"].sum()), border=True,
               help=f"{len(open_df)} open invoices")
cols[1].metric("High risk exposure", fmt_usd(high["AMOUNT_USD"].sum()), border=True,
               help=f"{len(high)} high risk invoices (score 80+)")
cols[2].metric("Invoices due within 3 days", f"{len(due3)}", border=True,
               help=f"{fmt_usd(due3['AMOUNT_USD'].sum())} due")
cols[3].metric("Approval bottlenecks", f"{len(delays)}", border=True,
               help="Open invoices pending approval more than 7 days")

left, right = st.columns(2)
with left:
    with st.container(border=True):
        st.subheader("Open exposure by risk level")
        by_level = (
            open_df.groupby("RISK_LEVEL", as_index=False)["AMOUNT_USD"].sum()
            .set_index("RISK_LEVEL").reindex(["High", "Medium", "Low"]).fillna(0)
        )
        st.bar_chart(by_level, y="AMOUNT_USD", y_label="USD", x_label="Risk level")

with right:
    with st.container(border=True):
        st.subheader("Top risk drivers")
        drivers = pd.DataFrame(
            {
                "Driver": ["Approval delay", "PO mismatch", "High value", "Due within 3 days", "On hold"],
                "Invoices": [open_df[c].sum() for c in
                             ["FLAG_APPROVAL_DELAY", "FLAG_PO_MISMATCH", "FLAG_HIGH_VALUE", "FLAG_DUE_SOON", "FLAG_ON_HOLD"]],
                "Exposure USD": [open_df.loc[open_df[c], "AMOUNT_USD"].sum() for c in
                                 ["FLAG_APPROVAL_DELAY", "FLAG_PO_MISMATCH", "FLAG_HIGH_VALUE", "FLAG_DUE_SOON", "FLAG_ON_HOLD"]],
            }
        ).sort_values("Invoices", ascending=False)
        st.dataframe(
            drivers, hide_index=True,
            column_config={"Exposure USD": st.column_config.NumberColumn(format="$%,.0f")},
        )

with st.container(border=True):
    st.subheader("High risk invoices requiring escalation")
    st.dataframe(
        high.sort_values(["RISK_SCORE", "AMOUNT_USD"], ascending=False)[
            ["INVOICE_ID", "VENDOR_NAME", "AMOUNT_USD", "RISK_SCORE", "ROOT_CAUSE", "DAYS_PENDING", "DUE_IN_DAYS", "APPROVER"]
        ],
        hide_index=True,
        column_config={"AMOUNT_USD": st.column_config.NumberColumn("Amount", format="$%,.0f")},
    )

with st.container(border=True):
    st.subheader("Vendors by high risk exposure")
    vend = (
        high.groupby("VENDOR_NAME", as_index=False)["AMOUNT_USD"].sum()
        .sort_values("AMOUNT_USD", ascending=False).set_index("VENDOR_NAME")
    )
    st.bar_chart(vend, y="AMOUNT_USD", y_label="USD", x_label="Vendor", horizontal=True)
