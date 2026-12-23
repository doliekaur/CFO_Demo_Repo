import streamlit as st

st.set_page_config(page_title="CFO invoice risk", page_icon=":material/account_balance:", layout="wide")

pages = st.navigation(
    {
        "Executive": [
            st.Page("app_pages/dashboard.py", title="Board briefing", icon=":material/insights:", default=True),
            st.Page("app_pages/command_center.py", title="Risk command center", icon=":material/table_view:"),
        ],
        "Intelligence": [
            st.Page("app_pages/copilot.py", title="AI copilot", icon=":material/auto_awesome:"),
        ],
    }
)

with st.sidebar:
    st.markdown("**CFO invoice risk**")
    st.caption("Accounts payable intelligence · powered by Snowflake Cortex agents")
    st.caption(":material/ac_unit: Snowflake native · `CFO_AGENTIC_DM`")

pages.run()
