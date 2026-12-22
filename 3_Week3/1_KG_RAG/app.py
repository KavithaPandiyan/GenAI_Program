"""The chatbot: step 5 (graph query) wrapped in NeMo Guardrails.   streamlit run app.py"""
import pandas as pd
import streamlit as st
import streamlit.components.v1  # noqa: F401  (fallback for older Streamlit)

from guarded_bot import GuardedSchemeBot
from step5_graph_query import graph_html
from ui_style import CSS, HERO, WELCOME, stats_html

st.set_page_config(page_title="TN Farmer Schemes Chatbot", page_icon="🌾", layout="wide")

st.markdown(CSS, unsafe_allow_html=True)

SAMPLES = [  # (icon, question)
    ("🫘", "Which schemes help pulses farmers?"),
    ("🎁", "What items can a farmer get free of cost?"),
    ("👩‍🌾", "Which schemes give training to farmers?"),
    ("🧪", "How do I get a soil health card?"),
    ("🌾", "நெல் விவசாயிகளுக்கு என்ன திட்டங்கள் உள்ளன?"),
    ("🏏", "Who won the IPL last year?"),
]
AVATARS = {"user": "🧑‍🌾", "assistant": "🌾"}
TAGS = {"user": '<span class="user-tag"></span>', "assistant": '<span class="bot-tag"></span>'}  # bubble colours


@st.cache_resource(show_spinner="Loading the knowledge graph and guardrails...")
def load_bot():
    return GuardedSchemeBot()


try:
    bot = load_bot()
    rag = bot.rag
except Exception as err:  # graph not built yet, wrong Neo4j password, missing key...
    st.error(f"Could not start the chatbot: {err}")
    st.info("Build the graph first:  python run_pipeline.py   then:  streamlit run app.py")
    st.stop()

with st.sidebar:
    st.header("🕸️ Knowledge graph")
    st.markdown(stats_html(rag.store.stats(), rag.store.kind), unsafe_allow_html=True)
    st.write("")
    use_rails = st.toggle("🛡️ NeMo Guardrails", value=True,
                          help="Input rail, output rail and fact-check rail around the graph answer")
    with st.expander("What's in the graph"):
        for label, names in rag.names.items():
            if label != "Scheme":
                st.markdown(f"**{label}** ({len(names)}): " + ", ".join(names[:25]) + (" ..." if len(names) > 25 else ""))
    st.subheader("💬 Try asking")
    for icon, q in SAMPLES:
        if st.button(f"{icon}  {q}", width="stretch"):
            st.session_state.pending = q
    if st.button("🗑️ Clear chat", width="stretch"):
        st.session_state.messages = []

st.markdown(HERO, unsafe_allow_html=True)

if "messages" not in st.session_state:
    st.session_state.messages = []
# st.chat_input always sits at the bottom of the page, wherever it is called
question = st.chat_input("Ask about a scheme, crop, subsidy or how to apply...") or st.session_state.pop("pending", None)
if not st.session_state.messages and not question:
    st.markdown(WELCOME, unsafe_allow_html=True)


def show_details(result: dict):
    with st.expander("🔎 How I found this answer"):
        if result.get("rail_checks") is not None:
            st.markdown("**Guardrails (NeMo)**" + (f" — :red[blocked by the {result['blocked_by']}]"
                                                    if result.get("blocked_by") else " — :green[passed]"))
            names = {"self_check_input": "Input rail (block?)", "self_check_output": "Output rail (block?)",
                     "self_check_facts": "Fact-check rail (grounded?)"}
            st.dataframe(pd.DataFrame([{"rail": names.get(c["rail"], c["rail"]), "LLM verdict": c["verdict"]}
                                       for c in result["rail_checks"]]), hide_index=True, width="stretch")
            if result.get("blocked_by") and result.get("raw_answer"):
                st.caption("Answer that was blocked:")
                st.text(result["raw_answer"][:1500])
        plan = {k: v for k, v in result["plan"].items() if v not in ([], "", None)}
        if plan:
            st.markdown("**1. Question → graph nodes (LLM plan)**")
            st.json(plan, expanded=False)
        if result["queries"]:
            st.markdown("**2. Graph queries**")
            st.code("\n\n".join(result["queries"]), language="cypher")
        if result["matches"]:
            st.markdown("**3. Schemes chosen** (score = 10 if named + 1 per matching filter)")
            st.dataframe(pd.DataFrame(result["matches"]), hide_index=True, width="stretch")
        if result["edges"]:
            st.markdown("**4. Facts sent to the LLM**")
            page = graph_html(result["edges"])
            if hasattr(st, "iframe"):
                st.iframe(page, height=450)
            else:  # older Streamlit
                st.components.v1.html(page, height=450)


for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar=AVATARS[msg["role"]]):
        st.markdown(TAGS[msg["role"]], unsafe_allow_html=True)
        st.markdown(msg["content"])
        if msg.get("result"):
            show_details(msg["result"])

if question:
    history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar=AVATARS["user"]):
        st.markdown(TAGS["user"], unsafe_allow_html=True)
        st.markdown(question)
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        st.markdown(TAGS["assistant"], unsafe_allow_html=True)
        with st.spinner("🌱 Searching the knowledge graph..."):
            try:
                result = bot.ask(question, history) if use_rails else rag.ask(question, history)
            except Exception as err:
                result = {"answer": f"Sorry, something went wrong: {err}", "plan": {}, "matches": [],
                          "queries": [], "edges": [], "contexts": []}
        st.markdown(result["answer"])
        show_details(result)
    st.session_state.messages.append({"role": "assistant", "content": result["answer"], "result": result})