import streamlit as st

from lib.data import INVOICE_COLUMNS, RISK_ORDER, invoices, money

df = invoices()

st.title("Invoice explorer")
st.caption("Slice the invoice book and export what you need.")

with st.container(border=True, horizontal=True, vertical_alignment="bottom"):
    search = st.text_input("Search invoice or vendor", placeholder="e.g. INV1055")
    levels = st.pills("Risk level", RISK_ORDER, selection_mode="multi", default=["High", "Medium"])
    vendors = st.multiselect("Vendor", sorted(df["VENDOR_NAME"].dropna().unique()))
    open_only = st.toggle("Open only", value=True)

view = df
if open_only:
    view = view[view["IS_OPEN"]]
if levels:
    view = view[view["RISK_LEVEL"].isin(levels)]
if vendors:
    view = view[view["VENDOR_NAME"].isin(vendors)]
if search:
    term = search.strip().lower()
    view = view[
        view["INVOICE_ID"].str.lower().str.contains(term, regex=False)
        | view["VENDOR_NAME"].str.lower().str.contains(term, regex=False)
    ]
view = view.sort_values(["RISK_SCORE", "AMOUNT_USD"], ascending=False)

with st.container(horizontal=True):
    st.metric("Invoices", len(view), border=True)
    st.metric("Exposure", money(view["AMOUNT_USD"].sum()), border=True)
    st.metric("Avg risk score", f"{view['RISK_SCORE'].mean():.0f}" if len(view) else "-", border=True)

cols = [c for c in INVOICE_COLUMNS if c in view.columns]
st.dataframe(view[cols], hide_index=True, column_config=INVOICE_COLUMNS, height=480)
st.download_button(
    "Download CSV", view[cols].to_csv(index=False), "bootcamp_invoices.csv", "text/csv", icon=":material/download:"
)
