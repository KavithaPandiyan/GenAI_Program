"""Multi-PDF RAG app with sources (Week 2 · Day 4).

Run:  streamlit run rag_app.py
Needs OPENAI_API_KEY in the environment (or in a .env file next to this file).
"""
import os
import tempfile

import streamlit as st
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

try:  # optional: lets you keep the key in .env, like Day 3
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

CHUNK_SIZE = 800
CHUNK_OVERLAP = 120

st.set_page_config(page_title="Multi-PDF RAG", page_icon="📚")
st.title("📚 Multi-PDF RAG with Sources")
st.caption("Upload several PDFs, ask a question, and see which file and page every answer came from.")

if not os.getenv("OPENAI_API_KEY"):
    st.error("OPENAI_API_KEY is not set. Add it to your environment or .env file, then restart.")
    st.stop()

# ---------- Sidebar settings ----------
with st.sidebar:
    st.header("Settings")
    top_k = st.slider("Chunks to retrieve (k)", 2, 10, 4)
    if st.button("Clear index and chat"):
        for key in ("store", "indexed_files", "chunk_count", "per_file", "history"):
            st.session_state.pop(key, None)
        st.rerun()


# ---------- Step 1: upload and index every PDF into ONE store ----------
def build_store(files):
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    chunks, per_file = [], {}
    for f in files:
        # PyPDFLoader needs a path, so save the upload to a temp file first.
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(f.getvalue())
            tmp_path = tmp.name
        try:
            pages = PyPDFLoader(tmp_path).load()
        finally:
            os.remove(tmp_path)

        for page in pages:
            # Replace the temp path with the real file name, so sources make sense.
            page.metadata["source"] = f.name
        file_chunks = splitter.split_documents(pages)  # page metadata carries through
        per_file[f.name] = len(file_chunks)
        chunks.extend(file_chunks)

    store = FAISS.from_documents(chunks, OpenAIEmbeddings())
    return store, len(chunks), per_file


files = st.file_uploader("Upload PDFs", type="pdf", accept_multiple_files=True)

if files:
    names = sorted(f.name for f in files)
    # Rebuild only when the set of uploaded files changes.
    if st.session_state.get("indexed_files") != names:
        with st.spinner(f"Reading, chunking and embedding {len(files)} PDF(s)..."):
            store, count, per_file = build_store(files)
        st.session_state.store = store
        st.session_state.indexed_files = names
        st.session_state.chunk_count = count
        st.session_state.per_file = per_file
        st.session_state.history = []

if "store" in st.session_state:
    st.success(
        f"Uploaded: {', '.join(st.session_state.indexed_files)}  \n"
        f"Indexed {st.session_state.chunk_count} chunks."
    )
    with st.expander("Chunks per file"):
        for name, n in st.session_state.per_file.items():
            st.write(f"- {name}: {n} chunks")
else:
    st.info("Upload one or more PDFs to begin.")
    st.stop()


# ---------- Step 2: answer with sources ----------
PROMPT = ChatPromptTemplate.from_template(
    """You answer questions using ONLY the numbered context passages below.
Each passage shows the file and page it came from.

Rules:
- Cite the passages you use with their numbers, like [1] or [2][3].
- If passages from different files disagree, do NOT pick one silently.
  Start your answer with "⚠️ The sources disagree:" and state what each file says, with citations.
  If one document says it overrides general guidance, mention that too.
- If the context does not contain the answer, say "I couldn't find this in the uploaded documents."

Context:
{context}

Question: {question}
Answer:"""
)

chain = PROMPT | ChatOpenAI(model="gpt-4o-mini", temperature=0) | StrOutputParser()


def page_label(doc):
    # PyPDFLoader counts pages from 0; people count from 1.
    return doc.metadata.get("page", 0) + 1


def format_context(docs):
    return "\n\n".join(
        f"[{i}] (file: {d.metadata['source']}, page {page_label(d)})\n{d.page_content}"
        for i, d in enumerate(docs, start=1)
    )


def show_sources(docs):
    unique = []
    for d in docs:
        ref = f"{d.metadata['source']} - page {page_label(d)}"
        if ref not in unique:
            unique.append(ref)
    st.markdown("**Sources:** " + " | ".join(unique))

    n_files = len({d.metadata["source"] for d in docs})
    st.caption(f"Retrieved {len(docs)} chunks from {len(unique)} page(s) across {n_files} file(s).")

    with st.expander("See the retrieved chunks"):
        for i, d in enumerate(docs, start=1):
            st.markdown(f"**[{i}] {d.metadata['source']} - page {page_label(d)}**")
            st.text(d.page_content)


if "history" not in st.session_state:
    st.session_state.history = []

for turn in st.session_state.history:
    with st.chat_message("user"):
        st.write(turn["question"])
    with st.chat_message("assistant"):
        st.write(turn["answer"])
        show_sources(turn["docs"])

question = st.chat_input("Ask a question about your PDFs")
if question:
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant"):
        with st.spinner("Searching all documents..."):
            docs = st.session_state.store.as_retriever(search_kwargs={"k": top_k}).invoke(question)
            answer = chain.invoke({"context": format_context(docs), "question": question})
        st.write(answer)
        show_sources(docs)
    st.session_state.history.append({"question": question, "answer": answer, "docs": docs})