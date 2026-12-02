import subprocess
import sys
from datetime import date

import streamlit as st

from chat import ask, todays_calendar

st.set_page_config(page_title="Second Brain", page_icon="🧠", layout="wide")
st.title("🧠 Second Brain")

if "history" not in st.session_state:
    st.session_state.history = []
    st.session_state.messages = []

with st.sidebar:
    st.header("Sync")
    if st.button("🔄 Sync everything", use_container_width=True):
        with st.spinner("Pulling calendar, Gmail, WhatsApp and re-indexing..."):
            for script in ["calendar_to_vault.py", "gmail_to_vault.py",
                           "whatsapp_to_vault.py", "index.py"]:
                r = subprocess.run([sys.executable, script], capture_output=True, text=True)
                st.write(f"`{script}`: " + ("done" if r.returncode == 0 else "failed"))
                if r.returncode != 0:
                    st.code(r.stderr[-500:])
    st.header("Quick actions")
    quick = None
    if st.button("☀️ Morning brief", use_container_width=True):
        quick = ("Give me a morning brief: today's events, then the most important "
                 "emails and messages I should act on.")
    if st.button("✉️ Needs a reply", use_container_width=True):
        quick = "Which emails or messages need a reply from me?"
    if st.button("📅 This week", use_container_width=True):
        quick = "What's on my calendar for the next 7 days?"
    if st.button("🗑️ Clear chat", use_container_width=True):
        st.session_state.history, st.session_state.messages = [], []
        st.rerun()

col1, col2 = st.columns([2, 1])

with col2:
    st.subheader(f"Today · {date.today().strftime('%a %d %b')}")
    cal = todays_calendar()
    st.markdown(cal.split("---", 2)[-1].strip() if cal else "_No calendar note for today._")

with col1:
    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])

    prompt = st.chat_input("Ask your second brain...") or quick
    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                reply = ask(prompt, st.session_state.history)
            st.markdown(reply)
        st.session_state.messages.append({"role": "assistant", "content": reply})