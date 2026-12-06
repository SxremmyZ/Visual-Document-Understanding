"""Navy visual theme for the Estate Mind (business) page. Scoped to that page only."""

from __future__ import annotations

import html

import streamlit as st

NAVY, NAVY_DARK, NAVY_MID, GOLD, PAPER, INK = "#0B1F3A", "#07152A", "#16396B", "#C9A227", "#F4F6FB", "#14213D"

CSS = f"""
<style>
.stApp {{ background: {PAPER}; }}
.block-container {{ max-width: 980px; padding-top: 1.6rem; padding-bottom: 7rem; }}
header[data-testid="stHeader"] {{ background: transparent; }}
footer, #MainMenu, [data-testid="stDeployButton"], [data-testid="stAppDeployButton"] {{ visibility: hidden; display: none; }}
html, body, [class*="css"], .stMarkdown, .stApp {{ font-family: -apple-system, "Segoe UI", "Helvetica Neue", Arial, sans-serif; }}

/* Hero */
.em-hero {{ background: linear-gradient(135deg, {NAVY_DARK} 0%, {NAVY} 55%, {NAVY_MID} 100%); border-radius: 20px;
  padding: 2.1rem 2.4rem; color: #fff; box-shadow: 0 10px 30px rgba(11,31,58,.25); position: relative; overflow: hidden; margin-bottom: 1.4rem; }}
.em-hero:after {{ content: ""; position: absolute; right: -60px; top: -60px; width: 260px; height: 260px; border-radius: 50%;
  background: radial-gradient(circle, rgba(201,162,39,.35), rgba(201,162,39,0) 70%); }}
.em-hero h1 {{ margin: 0; font-size: 2.3rem; font-weight: 750; letter-spacing: -0.02em; color: #fff !important; padding: 0; }}
.em-hero h1 .em-accent {{ color: {GOLD} !important; }}
.em-hero h1 a {{ display: none; }}
.em-hero p {{ margin: .45rem 0 1rem; color: #C9D6EA; font-size: 1.05rem; }}
.em-chip {{ display: inline-block; background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.2); color: #E8EEF8;
  border-radius: 999px; padding: .22rem .8rem; font-size: .82rem; margin-right: .5rem; }}
.em-chip.warn {{ background: rgba(201,162,39,.2); border-color: {GOLD}; color: #FFE9A6; }}

/* Steps / empty state */
.em-steps {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin: .5rem 0 1rem; }}
.em-step {{ background: #fff; border: 1px solid #E3E8F2; border-radius: 16px; padding: 1.3rem 1.2rem; box-shadow: 0 2px 10px rgba(11,31,58,.05); }}
.em-step b {{ display: inline-flex; align-items: center; justify-content: center; width: 2rem; height: 2rem; border-radius: 50%;
  background: {NAVY}; color: #fff; margin-bottom: .6rem; }}
.em-step h4 {{ margin: 0 0 .3rem; color: {NAVY}; font-size: 1.05rem; }}
.em-step p {{ margin: 0; color: #5B6B84; font-size: .93rem; line-height: 1.45; }}
.em-label {{ color: #5B6B84; font-size: .85rem; font-weight: 600; text-transform: uppercase; letter-spacing: .06em; margin: .6rem 0 .4rem; }}

/* Chat */
[data-testid="stChatMessage"] {{ border-radius: 18px; padding: 1rem 1.2rem; margin-bottom: .8rem; border: 1px solid #E3E8F2;
  background: #fff; box-shadow: 0 2px 10px rgba(11,31,58,.05); }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {{
  background: linear-gradient(135deg, {NAVY} 0%, {NAVY_MID} 100%); border-color: {NAVY}; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) * {{ color: #fff !important; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stChatMessageAvatarCustom"] {{ background: rgba(255,255,255,.18); }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) [data-testid="stChatMessageAvatarCustom"] {{ background: {GOLD}; }}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) [data-testid="stChatMessageAvatarCustom"] * {{ color: {NAVY} !important; }}
[data-testid="stChatInput"] {{ border: 1.5px solid #CBD5E6; border-radius: 16px; background: #fff; box-shadow: 0 6px 20px rgba(11,31,58,.10); }}
[data-testid="stChatInput"]:focus-within {{ border-color: {NAVY}; box-shadow: 0 6px 24px rgba(11,31,58,.22); }}
[data-testid="stBottom"] > div {{ background: linear-gradient(to top, {PAPER} 70%, rgba(244,246,251,0)); }}

/* Buttons in the main area */
.stApp button[kind="primary"] {{ background: {NAVY}; border: 0; color: #fff; border-radius: 12px; font-weight: 600; }}
.stApp button[kind="primary"]:hover {{ background: {NAVY_MID}; }}
.stApp button[kind="secondary"] {{ border-radius: 999px; border: 1px solid #CBD5E6; color: {NAVY}; background: #fff; }}
.stApp button[kind="secondary"]:hover {{ border-color: {NAVY}; color: {NAVY}; background: #EEF2FA; }}

/* Sidebar */
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, {NAVY_DARK} 0%, {NAVY} 100%); }}
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
[data-testid="stSidebar"] label p, [data-testid="stSidebar"] .stMarkdown p, [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {{ color: #E8EEF8; }}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,.15); }}
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] {{ background: rgba(255,255,255,.07); border: 1.5px dashed rgba(255,255,255,.35); border-radius: 14px; }}
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] * {{ color: #DCE6F5; }}
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button {{ background: #fff !important; color: {NAVY} !important; border-radius: 10px; border: 0 !important; }}
[data-testid="stSidebar"] [data-testid="stFileUploaderDropzone"] button * {{ color: {NAVY} !important; }}
[data-testid="stSidebar"] [data-baseweb="select"] > div {{ background: #fff; border-radius: 10px; }}
[data-testid="stSidebar"] [data-baseweb="select"] * {{ color: {INK}; }}
[data-testid="stSidebar"] button[kind="primary"] {{ background: {GOLD}; color: {NAVY}; }}
[data-testid="stSidebar"] button[kind="primary"]:hover {{ background: #DDB73A; }}
[data-testid="stSidebar"] button[kind="secondary"] {{ background: transparent; color: #E8EEF8; border: 1px solid rgba(255,255,255,.35); }}
[data-testid="stSidebar"] button[kind="secondary"]:hover {{ background: rgba(255,255,255,.12); color: #fff; border-color: #fff; }}
[data-testid="stSidebar"] [data-testid="stSidebarNav"] a span {{ color: #E8EEF8; }}
@media (max-width: 760px) {{ .em-steps {{ grid-template-columns: 1fr; }} .em-hero {{ padding: 1.4rem; }} }}
</style>
"""


def apply() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def hero(document_count: int, ai_ready: bool) -> None:
    docs = f"{document_count} document{'s' if document_count != 1 else ''} ready" if document_count else "No documents yet"
    status = '<span class="em-chip">AI assistant online</span>' if ai_ready else '<span class="em-chip warn">AI assistant not set up</span>'
    st.markdown(
        f'<div class="em-hero"><h1>Estate <span class="em-accent">Mind</span></h1>'
        f"<p>Ask questions about your leases, contracts, tables and notes, in plain English or Korean.</p>"
        f'<span class="em-chip">{html.escape(docs)}</span>{status}</div>',
        unsafe_allow_html=True,
    )


def steps() -> None:
    st.markdown(
        '<div class="em-steps">'
        '<div class="em-step"><b>1</b><h4>Upload</h4><p>Add a PDF or photo of a lease, rent roll or notes using the sidebar.</p></div>'
        '<div class="em-step"><b>2</b><h4>Ask</h4><p>Type a question the way you would ask a colleague.</p></div>'
        '<div class="em-step"><b>3</b><h4>Get answers</h4><p>Receive a clear answer with the pages it came from.</p></div>'
        "</div>",
        unsafe_allow_html=True,
    )
