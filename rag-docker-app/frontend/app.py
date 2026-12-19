"""General RAG - Streamlit frontend. Every RAG setting is adjustable on screen."""
import os
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv

# One shared .env in the project root (spotify-rag/.env). In Docker, Compose passes the values in.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")
API_URL = os.getenv("API_URL", "http://localhost:8000")

st.set_page_config(page_title="Spotify RAG", page_icon="🎧", layout="wide")

# Colours and widgets come from frontend/.streamlit/config.toml (light theme).
# This CSS only adds the hero banner, stat cards and source pills, all with high-contrast text.
st.markdown(
    """
<style>
.block-container { padding-top: 2rem; max-width: 1200px; }
[data-testid="stSidebar"] { border-right: 1px solid #E3E8E5; }

.hero {
    background: linear-gradient(135deg, #1DB954 0%, #148A3E 45%, #0F3D22 100%);
    border-radius: 20px; padding: 1.6rem 2rem; margin-bottom: 1.2rem;
    display: flex; align-items: center; gap: 1.4rem;
    box-shadow: 0 10px 28px rgba(20,138,62,0.22);
}
.hero .disc {
    width: 74px; height: 74px; border-radius: 50%; flex-shrink: 0;
    background: radial-gradient(circle, #1DB954 0 12%, #111 13% 30%, #222 31% 100%);
    border: 3px solid #0B0B0B; animation: spin 4s linear infinite;
}
@keyframes spin { to { transform: rotate(360deg); } }
.hero h1 { margin: 0; font-size: 2.2rem; font-weight: 800; color: #FFFFFF; letter-spacing: -0.5px; }
.hero p  { margin: 0.3rem 0 0 0; font-size: 1.02rem; color: #EAFBF0; }
.eq { display:flex; gap:4px; align-items:flex-end; height:26px; margin-left:auto; }
.eq span { width:6px; background:#FFFFFF; border-radius:3px; animation: bounce 1s ease-in-out infinite; }
.eq span:nth-child(2){animation-delay:.15s} .eq span:nth-child(3){animation-delay:.3s}
.eq span:nth-child(4){animation-delay:.45s} .eq span:nth-child(5){animation-delay:.6s}
@keyframes bounce { 0%,100% {height:6px;} 50% {height:26px;} }

.stat { background:#FFFFFF; border:1px solid #E3E8E5; border-radius:14px; padding:0.9rem 1rem;
        box-shadow: 0 2px 10px rgba(0,0,0,0.05); }
.stat .label { color:#5F6B66; font-size:0.78rem; text-transform:uppercase; letter-spacing:0.6px; font-weight:600; }
.stat .value { color:#121212; font-size:1.45rem; font-weight:800; margin-top:0.15rem; }
.stat .value.green { color:#14833B; }

.pill { display:inline-block; background:#E7F8EE; border:1px solid #1DB954; color:#0F6B30;
        border-radius:999px; padding:0.15rem 0.75rem; margin:0.2rem 0.25rem 0 0; font-size:0.85rem; font-weight:600; }
.used { color:#5F6B66; font-size:0.82rem; }
.doc  { color:#121212; font-weight:600; font-size:0.92rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }

/* Primary buttons: black text on green is easier to read than white */
button[kind="primary"] { color:#000000 !important; font-weight:700; border-radius:999px; }
button[kind="secondary"] { border-radius:999px; }
footer { visibility:hidden; }
</style>
<div class="hero">
  <div class="disc"></div>
  <div>
    <h1>Spotify RAG</h1>
    <p>Load any PDF, tune the RAG knobs, and ask away. Every answer shows its file and page.</p>
  </div>
  <div class="eq"><span></span><span></span><span></span><span></span><span></span></div>
</div>
""",
    unsafe_allow_html=True,
)


def api(method, path, **kwargs):
    return requests.request(method, f"{API_URL}{path}", timeout=300, **kwargs)


def show_error(r):
    try:
        detail = r.json().get("detail", r.text)
    except ValueError:
        detail = r.text
    if isinstance(detail, list):  # FastAPI validation errors
        detail = "; ".join(d.get("msg", str(d)) for d in detail)
    st.error(detail)


try:
    stats = api("GET", "/stats").json()
except requests.RequestException:
    st.error(f"Backend not reachable at {API_URL}. Start the backend first, then refresh.")
    st.stop()

idx = stats["settings"]

# ================= SIDEBAR: documents + all the knobs =================
with st.sidebar:
    # ---- 1. Documents ----
    st.header("📁 Documents")
    def short(name, n=26):
        return name if len(name) <= n else name[: n - 3] + "..."

    for name, info in stats["files"].items():
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        c1.markdown(
            f'<div class="doc" title="{name}">📄 {short(name)}</div>'
            f'<div class="used">{info["pages"]} pages · {info["chunks"]} chunks</div>',
            unsafe_allow_html=True)
        if c2.button("", icon=":material/delete:", key=f"del_{name}", help=f"Remove {name}"):
            api("DELETE", f"/documents/{name}")
            st.rerun()
    for name in stats["pending_files"]:
        st.markdown(f'<div class="doc" title="{name}">⏳ {short(name)}</div>'
                    f'<div class="used">uploaded, not indexed yet</div>', unsafe_allow_html=True)
    if not stats["files"] and not stats["pending_files"]:
        st.info("No documents yet. Upload PDFs on the main screen 👉")
    if stats["files"] or stats["pending_files"]:
        if st.button("🧹 Remove all documents", width="stretch"):
            api("DELETE", "/documents")
            st.session_state.history = []
            st.rerun()

    st.divider()

    # ---- 2. Indexing settings (need a re-index) ----
    st.header("✂️ Indexing")
    chunk_size = st.slider("Chunk size (characters)", 200, 3000, int(idx["chunk_size"]), step=50,
                           help="Bigger = more context per chunk but blurrier search. Smaller = precise but may split facts.")
    max_overlap = min(1000, chunk_size - 50)
    chunk_overlap = st.slider("Chunk overlap (characters)", 0, max_overlap,
                              min(int(idx["chunk_overlap"]), max_overlap), step=25,
                              help="Text repeated between neighbouring chunks so sentences at the edges aren't lost.")
    changed = (chunk_size, chunk_overlap) != (idx["chunk_size"], idx["chunk_overlap"])
    needs_build = changed or bool(stats["pending_files"])
    if needs_build:
        st.warning("Settings or documents changed: rebuild the index to apply.")
    if st.button("🔨 Build index" if needs_build else "🔁 Rebuild index", width="stretch",
                 disabled=not (stats["files"] or stats["pending_files"])):
        with st.spinner("Chunking and embedding... 🎶"):
            r = api("POST", "/index", json={"chunk_size": chunk_size, "chunk_overlap": chunk_overlap})
        if r.ok:
            st.toast(f"Indexed {r.json()['chunks']} chunks ✅")
            st.rerun()
        else:
            show_error(r)
    st.caption(f"Current index: size {idx['chunk_size']} · overlap {idx['chunk_overlap']} · "
               f"{stats['chunks']} chunks")

    st.divider()

    # ---- 3. Retrieval + answer settings (apply instantly) ----
    st.header("🎚️ Retrieval & answer")
    k = st.slider("Top-k chunks sent to the LLM", 1, 15, 4,
                  help="More chunks = more context, but more noise and cost.")
    candidates = st.slider("Candidates before rerank", k, 30, max(k, 10),
                           help="How many chunks BM25 + vector search hand to the reranker.")
    use_rerank = st.toggle("🎯 Use reranker", value=True)
    st.caption(f"Reranker: {stats['reranker']}")
    temperature = st.slider("Temperature", 0.0, 1.5, 0.0, step=0.1,
                            help="0 = factual and repeatable. Higher = more creative wording.")
    model = st.selectbox("Model", stats["models"])

    st.divider()
    if st.button("🗑️ Clear chat", width="stretch"):
        st.session_state.history = []
        st.rerun()


# ================= MAIN: chat =================
def show_answer(turn):
    st.markdown(turn["answer"])
    st.markdown("**Sources:** " + "".join(
        f'<span class="pill">📄 {s["file"]} · p{s["page"]}</span>' for s in turn["sources"]),
        unsafe_allow_html=True)
    u = turn["used"]
    st.markdown(
        f"<span class='used'>k={u['k']} · candidates={u['candidates']} · temperature={u['temperature']} · "
        f"chunk {u['chunk_size']}/{u['chunk_overlap']} · {u['model']} · "
        f"{'reranked' if turn['reranked'] else 'no rerank'}</span>",
        unsafe_allow_html=True)
    with st.expander("🧪 How the chunks were ranked (vector · BM25 · RRF · rerank)"):
        st.caption("1 = best; – = not found by that method. Rows with a Final rank went to the LLM.")
        def cell(v):
            return "–" if v is None else str(v)

        st.dataframe([
            {"Final": cell(t["final_rank"]), "File": t["file"], "Page": t["page"],
             "Vector": cell(t["vector_rank"]), "BM25": cell(t["bm25_rank"]), "RRF": t["rrf_rank"],
             "Rerank score": cell(t["rerank_score"]), "Chunk starts with": t["preview"]}
            for t in turn["trace"]
        ], hide_index=True, width="stretch")
    with st.expander("🔍 Retrieved chunks (full text)"):
        for i, c in enumerate(turn["chunks"], start=1):
            st.markdown(f"**[{i}] {c['file']} · page {c['page']}**")
            st.text(c["text"])


if "history" not in st.session_state:
    st.session_state.history = []

# ---------- Status cards ----------
reranker_on = stats["reranker"].startswith("on")
cards = [
    ("Documents", len(stats["files"]), False),
    ("Chunks indexed", stats["chunks"], False),
    ("Chunk size / overlap", f"{idx['chunk_size']} / {idx['chunk_overlap']}", False),
    ("Reranker", "On" if reranker_on else "Off", reranker_on),
]
for col, (label, value, green) in zip(st.columns(4), cards):
    col.markdown(
        f'<div class="stat"><div class="label">{label}</div>'
        f'<div class="value{" green" if green else ""}">{value}</div></div>',
        unsafe_allow_html=True,
    )
st.write("")

# ---------- Upload PDFs (main screen) ----------
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0

no_docs = stats["chunks"] == 0
with st.expander("📤 Upload your PDFs", expanded=no_docs):
    st.markdown("Drop one or more PDFs on **any topic**. They are chunked and indexed with the "
                "chunk size and overlap set in the sidebar.")
    uploads = st.file_uploader("Choose PDF files", type="pdf", accept_multiple_files=True,
                               key=f"uploader_{st.session_state.uploader_key}",
                               label_visibility="collapsed")
    if uploads:
        st.caption(f"{len(uploads)} file(s) selected: " + ", ".join(u.name for u in uploads))
        if st.button("🚀 Upload & build index", type="primary"):
            with st.spinner("Uploading..."):
                r = api("POST", "/upload",
                        files=[("files", (u.name, u.getvalue(), "application/pdf")) for u in uploads])
            if not r.ok:
                show_error(r)
            else:
                with st.spinner("Chunking and embedding... 🎶"):
                    r = api("POST", "/index", json={"chunk_size": chunk_size, "chunk_overlap": chunk_overlap})
                if r.ok:
                    st.session_state.uploader_key += 1   # clears the file picker
                    st.toast(f"Indexed {r.json()['chunks']} chunks from {len(r.json()['files'])} file(s) ✅")
                    st.rerun()
                else:
                    show_error(r)

if no_docs:
    st.info("👆 Upload a PDF to start asking questions.")
    st.stop()

SAMPLES = [
    "Summarise these documents in 5 bullet points.",
    "What are the main topics covered?",
    "List the key terms and what they mean.",
    "What are the most important numbers or facts?",
]
if not st.session_state.history:
    st.markdown("#### 🎵 Try one of these")
    cols = st.columns(len(SAMPLES))
    for i, q in enumerate(SAMPLES):
        if cols[i].button(q, key=f"sample_{i}", width="stretch", type="secondary"):
            st.session_state.pending = q
            st.rerun()

for turn in st.session_state.history:
    with st.chat_message("user", avatar="🙋‍♀️"):
        st.write(turn["question"])
    with st.chat_message("assistant", avatar="🎧"):
        show_answer(turn)

question = st.chat_input("Ask anything about your PDFs...") or st.session_state.pop("pending", None)
if question:
    with st.chat_message("user", avatar="🙋‍♀️"):
        st.write(question)
    with st.chat_message("assistant", avatar="🎧"):
        with st.spinner("Searching your documents... 🎶"):
            r = api("POST", "/ask", json={"question": question, "k": k, "candidates": candidates,
                                         "temperature": temperature, "use_rerank": use_rerank,
                                         "model": model})
        if r.ok:
            turn = {"question": question, **r.json()}
            show_answer(turn)
            st.session_state.history.append(turn)
        else:
            show_error(r)