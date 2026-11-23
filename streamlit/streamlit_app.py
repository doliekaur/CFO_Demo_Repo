import streamlit as st

st.set_page_config(page_title="CFO invoice risk", page_icon=":material/account_balance:", layout="wide")

pages = st.navigation(
    [
        st.Page("app_pages/dashboard.py", title="CFO dashboard", icon=":material/dashboard:", default=True),
        st.Page("app_pages/command_center.py", title="Risk command center", icon=":material/table_view:"),
        st.Page("app_pages/copilot.py", title="AI copilot", icon=":material/smart_toy:"),
    ]
)
pages.run()
