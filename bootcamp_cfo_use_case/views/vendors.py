import streamlit as st

from lib.data import money, open_invoices

df = open_invoices()

st.title("Vendors & approvers")
st.caption("Where risk concentrates, and who is holding up approvals.")

vendors = (
    df.groupby("VENDOR_NAME")
    .agg(
        invoices=("INVOICE_ID", "count"),
        exposure=("AMOUNT_USD", "sum"),
        high_risk=("RISK_LEVEL", lambda s: int((s == "High").sum())),
        avg_score=("RISK_SCORE", "mean"),
    )
    .sort_values("exposure", ascending=False)
    .reset_index()
)
approvers = (
    df[df["FLAG_APPROVAL_DELAY"]]
    .groupby("APPROVER")
    .agg(delayed=("INVOICE_ID", "count"), exposure=("AMOUNT_USD", "sum"), max_days=("DAYS_PENDING", "max"))
    .sort_values("delayed", ascending=False)
    .reset_index()
)

if len(vendors):
    v = vendors.iloc[0]
    st.info(f"**{v['VENDOR_NAME']}** carries the most open exposure: {money(v['exposure'])} "
            f"across {v['invoices']} invoices.", icon=":material/domain:")
if len(approvers):
    a = approvers.iloc[0]
    st.warning(f"**{a['APPROVER']}** has {a['delayed']} invoices waiting more than 7 days "
               f"({money(a['exposure'])}).", icon=":material/hourglass_top:")

left, right = st.columns(2)
with left.container(border=True):
    st.subheader("Open exposure by vendor")
    st.bar_chart(vendors.head(10), x="VENDOR_NAME", y="exposure", horizontal=True,
                 x_label="Exposure (USD)", y_label="Vendor")
    st.dataframe(
        vendors, hide_index=True,
        column_config={
            "VENDOR_NAME": "Vendor",
            "invoices": "Invoices",
            "exposure": st.column_config.NumberColumn("Exposure", format="$%,.0f"),
            "high_risk": "High risk",
            "avg_score": st.column_config.NumberColumn("Avg score", format="%.0f"),
        },
    )

with right.container(border=True):
    st.subheader("Approval bottlenecks")
    if approvers.empty:
        st.success("No approvals are pending more than 7 days.", icon=":material/check_circle:")
    else:
        st.bar_chart(approvers, x="APPROVER", y="delayed", x_label="Approver", y_label="Delayed invoices")
        st.dataframe(
            approvers, hide_index=True,
            column_config={
                "APPROVER": "Approver",
                "delayed": "Delayed invoices",
                "exposure": st.column_config.NumberColumn("Exposure", format="$%,.0f"),
                "max_days": "Longest wait (days)",
            },
        )
