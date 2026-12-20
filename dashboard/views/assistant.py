"""Page 4: ask questions in plain English."""

import pandas as pd
import streamlit as st

from api_client import call

TURNS_REMEMBERED = 3
EXAMPLES = [
    "Which month had the highest net sales?",
    "How many customers are at high risk, and how was that group chosen?",
    "Do churned customers ever come back?",
]

st.title("Ask about your customers")
st.caption("An AI model writes the query and the answer, and it can make mistakes. "
           "Open the details under each answer to check them. "
           "You can ask follow-ups: it remembers your last three questions until you close this page.")

history = st.session_state.setdefault("assistant_history", [])


def show_reply(reply: dict) -> None:
    if reply["understood_as"]:
        st.caption(f"Understood as: {reply['understood_as']}")
    st.write(reply["answer"].replace("$", r"\$"))
    if reply["sql"]:
        with st.expander(f"Data used (rows: {len(reply['rows'])})"):
            st.dataframe(pd.DataFrame(reply["rows"]), hide_index=True)
            st.code(reply["sql"], language="sql", wrap_lines=True)
    if reply["sources"]:
        with st.expander(f"Documents used ({len(reply['sources'])})"):
            for source in reply["sources"]:
                st.markdown(f"**{source['heading']}** ({source['document']})")
                st.write(source["text"])


question = st.chat_input("Ask a question about sales, customers or churn", max_chars=300)
if not history and not question:
    st.write("Try one of these:")
    for example in EXAMPLES:
        if st.button(example):
            question = example

if history and st.button("New conversation", icon=":material/restart_alt:"):
    history.clear()
    st.rerun()

for old in history:
    st.chat_message("user").write(old["question"])
    with st.chat_message("assistant"):
        show_reply(old["reply"])

if question:
    st.chat_message("user").write(question)
    with st.chat_message("assistant"):
        with st.spinner("Looking into it..."):
            earlier = [
                # Send the complete version of each question, so follow-ups can build on follow-ups.
                {"question": old["reply"]["understood_as"] or old["question"],
                 "answer": old["reply"]["answer"][:4000]}
                for old in history[-TURNS_REMEMBERED:]
            ]
            answer = call("POST", "/assistant/ask", json={"question": question, "history": earlier})
        show_reply(answer)
    history.append({"question": question, "reply": answer})
