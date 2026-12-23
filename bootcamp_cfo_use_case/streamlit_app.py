import streamlit as st

st.set_page_config(page_title="Bootcamp CFO Use Case", page_icon=":material/payments:", layout="wide")

nav = st.navigation(
    {
        "Analyze": [
            st.Page("views/overview.py", title="CFO overview", icon=":material/space_dashboard:", default=True),
            st.Page("views/invoices.py", title="Invoice explorer", icon=":material/receipt_long:"),
            st.Page("views/vendors.py", title="Vendors & approvers", icon=":material/groups:"),
        ],
        "Ask": [
            st.Page("views/assistant.py", title="CFO assistant", icon=":material/smart_toy:"),
            st.Page("views/efficiency.py", title="Agent efficiency", icon=":material/speed:"),
        ],
    }
)

with st.sidebar:
    st.markdown("### :material/payments: Bootcamp CFO")
    st.caption("Accounts payable payment risk, powered by Snowflake Cortex Agents.")
    if st.button("Refresh data", icon=":material/refresh:", width="stretch"):
        st.cache_data.clear()
        st.rerun()

nav.run()
