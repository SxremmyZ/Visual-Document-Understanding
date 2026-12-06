"""Estate Mind entry point: routes between the business and engineering pages."""

import streamlit as st

from src.access import require_password

st.set_page_config(page_title="Estate Mind", page_icon=":material/home_work:", layout="wide")

require_password()

navigation = st.navigation([
    st.Page("app_pages/business.py", title="Estate Mind", icon=":material/chat:", default=True),
    st.Page("app_pages/engineering.py", title="Engineering Workbench", icon=":material/engineering:"),
])
navigation.run()
