import streamlit as st

from lib.agent import ask

st.title("CFO assistant")
st.caption("Ask the Cortex orchestrator agent anything about invoice payment risk.")

if "chat" not in st.session_state:
    st.session_state.chat = []

STARTERS = [
    "Which invoices are most at risk this week?",
    "How much cash is tied up in high-risk invoices?",
    "Which approvers are causing delays?",
    "Write a short CFO briefing on AP risk.",
]

if not st.session_state.chat:
    with st.container(horizontal=True):
        for i, s in enumerate(STARTERS):
            if st.button(s, key=f"starter_{i}", icon=":material/lightbulb:"):
                st.session_state.queued = s
elif st.button("New conversation", icon=":material/restart_alt:"):
    st.session_state.chat = []
    st.rerun()

for m in st.session_state.chat:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("steps"):
            st.caption("Agents used: " + ", ".join(m["steps"]))

question = st.chat_input("Ask about invoices, vendors, approvals...") or st.session_state.pop("queued", None)
if question:
    st.session_state.chat.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        with st.spinner("Thinking with Cortex agents..."):
            try:
                answer, steps = ask([{"role": m["role"], "content": m["content"]} for m in st.session_state.chat])
            except Exception as exc:
                answer, steps = f":red[Agent call failed: {exc}]", []
        st.markdown(answer or "_No answer returned._")
        if steps:
            st.caption("Agents used: " + ", ".join(steps))
    st.session_state.chat.append({"role": "assistant", "content": answer, "steps": steps})
