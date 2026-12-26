"""Step 10: Streamlit chatbot.

    python -m streamlit run app.py
"""
import base64
import re

import streamlit as st

import config
from rag.pipeline import run

st.set_page_config(page_title="TNAU Paddy Schemes Chatbot", page_icon="🌾", layout="wide")

BANNER = """
<style>
.banner{position:relative;overflow:hidden;border-radius:14px;background:linear-gradient(#DDF0F7,#F6F8E4);
        padding:22px 28px 54px;margin-bottom:8px}
.banner h1{font-size:1.9rem;margin:0;padding:0;color:#1F4D33}
.banner p{margin:6px 0 0;color:#38513F;max-width:44rem}
.banner img{position:absolute;left:0;bottom:0;width:100%;height:64px;object-fit:cover;object-position:bottom}
</style>
<div class="banner"><h1>Paddy Schemes Assistant</h1>
<p>Ask about subsidies, eligibility and officers in English, Tamil or Tanglish.
Answers come from the TNAU Agritech Portal.</p>
<img alt="" src="data:image/svg+xml;base64,FIELD"></div>"""


FIELD_CSS = """.stalk{transform-box:fill-box;transform-origin:bottom center;animation:sway 4s ease-in-out infinite alternate}
.stalk.b{animation-delay:-1.4s}.stalk.c{animation-delay:-2.7s}
@keyframes sway{from{transform:rotate(-4deg)}to{transform:rotate(5deg)}}
@media (prefers-reduced-motion:reduce){.stalk{animation:none}}"""


def field():
    """A small animated paddy field, as an image."""
    one = ('<g class="stalk {c}"><path d="M{x} 60 Q{x} 34 {t} 16" stroke="#5E9A4B" stroke-width="2.5" fill="none"/>'
           '<path d="M{x} 50 Q{l} 40 {l} 28" stroke="#7DB25F" stroke-width="2.5" fill="none"/>'
           '<ellipse cx="{t}" cy="18" rx="3" ry="7" fill="#D9A93A"/><ellipse cx="{u}" cy="25" rx="3" ry="6" fill="#E4BC57"/></g>')
    plants = "".join(one.format(c="abc"[n % 3], x=x, t=x + 9, u=x + 12, l=x - 9) for n, x in enumerate(range(14, 1600, 26)))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 64" preserveAspectRatio="xMidYMax slice">'
           f'<style>{FIELD_CSS}</style>{plants}<rect y="58" width="1600" height="6" fill="#8DB36A"/></svg>')
    return base64.b64encode(svg.encode()).decode()


EXAMPLES = ["What is the subsidy for a conoweeder?", "Which schemes does the Joint Director handle?",
            "Pumpset subsidy for SC/ST farmers", "நெல் விதைக்கு என்ன மானியம் கிடைக்கும்?",
            "Seed village scheme-ku yaara contact pannanum?", "What is the latest MSP for paddy?"]

VERDICTS = {"correct": "the page has the answer", "ambiguous": "the page has a part of it",
            "incorrect": "the page does not have it"}


def sidebar():
    with st.sidebar:
        st.header("Retrieval")
        rag = st.toggle("RAG", True, help="Vector search + BM25, then rerank")
        kg = st.toggle("KG RAG", True, help="Facts and relationships from the knowledge graph")
        mode = {(1, 1): "Hybrid RAG", (1, 0): "RAG only", (0, 1): "KG RAG only", (0, 0): "Nothing selected"}[(rag, kg)]
        st.caption(f"Mode: **{mode}**")
        st.header("Quality")
        check1 = st.toggle("Check 1: grade what was found", True, help="Corrective RAG, before the LLM answers")
        check2 = st.toggle("Check 2: score the answer", True, help="Score out of 10, after the LLM answers")
        web = st.toggle("Web search as backup", True, help="Used only when a check fails")
        st.header("Schemes")
        regions = st.multiselect("Regions", config.REGIONS, config.DEFAULT_REGIONS,
                                 help="A state named in the question is always used")
        details = st.toggle("Show how each answer was made", True)
        if st.button("Clear chat", width="stretch"):
            st.session_state.chat = []
            st.rerun()
    return dict(use_rag=rag, use_kg=kg, use_check1=check1, use_check2=check2, use_web=web,
                regions=regions or None), mode, details


def graph_picture(facts):
    """The facts that were used, drawn as a small graph."""
    safe = lambda t: re.sub(r'["\\]', "'", t)
    wrap = lambda t: "\\n".join(re.findall(r".{1,26}(?:\s|$)|\S{26}", safe(t))[:5])
    lines, seen = [], set()
    for f in facts[:14]:
        a, b = safe(f["scheme"]), safe(f["value"])
        for name, style in ((a, 'fillcolor="#CFE6CF",shape=box'), (b, 'fillcolor="#FBE8B8",shape=box')):
            if name not in seen:
                seen.add(name)
                lines.append(f'"{name}" [label="{wrap(name)}",{style}];')
        lines.append(f'"{a}" -> "{b}" [label="{f["relation"]}"];')
    return ('digraph { rankdir=LR; bgcolor="transparent"; node [style="filled,rounded",color="#7A8F7E",fontname="Arial",'
            'fontsize=11]; edge [color="#7A8F7E",fontname="Arial",fontsize=9]; ' + " ".join(lines) + " }")


def show_details(r, mode):
    check1, check2 = r["check1"], r["check2"]
    label = f"How this answer was made ({mode}"
    label += f", score {check2['score']}/10)" if check2 else ")"
    with st.expander(label):
        steps, chunks_tab, graph_tab, sources_tab = st.tabs(["Steps", "RAG chunks", "Knowledge graph", "Sources"])
        with steps:
            rows = [("Guardrails", ", ".join(r["guardrails"]) or "Nothing found"),
                    ("Self-RAG", f"Needs a search. Searched for: {r['plan']['english_question']}"),
                    ("Regions", ", ".join(r["regions"]))]
            if check1:
                rows.append(("Check 1", f"**{check1['verdict']}** ({VERDICTS[check1['verdict']]}). Kept chunks: "
                             f"{check1['chunks']}. Kept graph facts: {check1['facts']}. {check1['reason']}"))
            web = r["web"]
            rows.append(("Web search", "Not needed" if web is None else f"Failed: {web['error']}" if web["error"]
                         else f"Used, {len(web['sources'])} sources"))
            for t in (check2 or {}).get("tries", []):
                rows.append(("Check 2", f"**{t['score']}/10** ({t['step']}). {t['problem'] or 'No problem found.'}"))
            for name, text in rows:
                left, right = st.columns([1, 5])
                left.markdown(f"**{name}**")
                right.markdown(text)
        with chunks_tab:
            if not r["chunks"]:
                st.caption("No chunks were used for this answer.")
            for c in r["chunks"]:
                st.markdown(f"**{c['scheme']}**, part {c['part']}, " + (
                    f"rerank score {c['score']:.3f}" if c["score"] else "added by the knowledge graph"))
                st.text(c["text"].split("\n", 2)[-1])
        with graph_tab:
            if r["facts"]:
                st.graphviz_chart(graph_picture(r["facts"]), width="stretch" if len(r["facts"]) > 5 else "content")
                st.dataframe([{"Scheme": f["scheme"], "Relationship": f["relation"], "Value": f["value"]}
                              for f in r["facts"]], hide_index=True, width="stretch")
            else:
                st.caption("No graph facts were used for this answer.")
        with sources_tab:
            for s in r["sources"]:
                st.markdown(f"- [{s['title'].replace('[', '(').replace(']', ')')}]({s['url']})")


def show_answer(message, details):
    r = message["result"]
    st.markdown(r["answer"])
    if r["note"]:
        st.caption(r["note"])
    if details and r["route"] == "retrieve":
        show_details(r, message["mode"])


def main():
    chat = st.session_state.setdefault("chat", [])
    options, mode, details = sidebar()
    typed = st.chat_input("Ask about a scheme, subsidy or officer")
    question = typed or st.session_state.pop("example", None)

    if not chat and not question:
        st.html(BANNER.replace("FIELD", field()))
        st.markdown("**Try one of these**")
        columns = st.columns(2)
        for n, example in enumerate(EXAMPLES):
            if columns[n % 2].button(example, key=f"example{n}", width="stretch"):
                st.session_state.example = example
                st.rerun()

    for message in chat:
        with st.chat_message(message["role"], avatar="🧑‍🌾" if message["role"] == "user" else "🌾"):
            if message["role"] == "user":
                st.markdown(message["content"])
            else:
                show_answer(message, details)

    if not question:
        return
    if not (options["use_rag"] or options["use_kg"]):
        st.warning("Turn on RAG or KG RAG in the sidebar first.")
        return
    place = st.chat_message("user", avatar="🧑‍🌾").empty()
    with st.chat_message("assistant", avatar="🌾"):
        try:
            with st.spinner("Searching the schemes and checking the answer..."):
                history = [{"role": m["role"], "content": m["content"]} for m in chat[-4:]]
                r = run(question, history, **options)
        except Exception as error:
            st.error(f"The answer could not be created ({type(error).__name__}). Check your internet connection "
                     "and the OpenAI key in .env, then ask again.")
            print(f"ERROR {type(error).__name__}: {error}")
            return
        place.markdown(r["question"])                        # personal numbers are already removed here
        chat += [{"role": "user", "content": r["question"]},
                 {"role": "assistant", "content": r["answer"], "result": r, "mode": mode}]
        show_answer(chat[-1], details)


main()
