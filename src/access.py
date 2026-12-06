"""Password gate for deployed copies. Local runs without APP_PASSWORD stay open."""

from __future__ import annotations

import hmac
import os
import time
from pathlib import Path

import streamlit as st


def _configured_password() -> str:
    try:
        return str(st.secrets.get("APP_PASSWORD", "")) or os.getenv("APP_PASSWORD", "")
    except FileNotFoundError:
        return os.getenv("APP_PASSWORD", "")


def require_password() -> None:
    """Stop the script until the visitor enters the password. Fails closed on Hugging Face Spaces."""
    password = _configured_password()
    if not password:
        if os.getenv("SPACE_ID") or Path(__file__).resolve().parts[:3] == ("/", "mount", "src"):  # hosted: never run open
            st.error("This deployment has no APP_PASSWORD secret, so it is locked. Ask the owner to set it.")
            st.stop()
        return
    if st.session_state.get("authenticated"):
        return
    st.markdown("## Estate Mind")
    st.caption("Enter the access password to continue.")
    with st.form("login"):
        attempt = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Enter", type="primary")
    if submitted:
        if hmac.compare_digest(attempt.encode(), password.encode()):
            st.session_state["authenticated"] = True
            st.rerun()
        time.sleep(1.5)  # slows down guessing
        st.error("Incorrect password.")
    st.stop()
