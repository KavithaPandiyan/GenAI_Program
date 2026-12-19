"""General-purpose RAG backend (FastAPI). Works with any text-based PDF.

Pipeline
  Indexing : PDFs -> pages -> chunks (chunk_size / chunk_overlap set from the UI)
             -> OpenAI embeddings -> FAISS (saved to disk) + BM25 keyword index
  Question : FAISS top-N (meaning) + BM25 top-N (exact words)
             -> Reciprocal Rank Fusion -> FlashRank cross-encoder rerank
             -> top-k chunks -> LLM (temperature set from the UI) -> answer + sources

Endpoints
  GET    /health          is the API up?
  GET    /stats           documents, chunk counts, current index settings, reranker status
  POST   /upload          upload one or more PDFs (saved to DATA_DIR, not indexed yet)
  POST   /index           (re)build the index with chunk_size / chunk_overlap
  DELETE /documents/{name} remove one PDF  ·  DELETE /documents  remove all
  POST   /search          retrieval only (no LLM cost) -> ranking trace
  POST   /ask             full RAG answer with k, temperature, candidates, rerank on/off
"""
import json
import os
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel, Field, model_validator
from rank_bm25 import BM25Okapi

# One shared .env in the project root (spotify-rag/.env). In Docker, Compose passes the values in.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
INDEX_DIR = Path(os.getenv("INDEX_DIR", "vectorstore"))
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
RERANK_MODEL = os.getenv("RERANK_MODEL", "ms-marco-MiniLM-L-12-v2")
USE_RERANKER = os.getenv("USE_RERANKER", "true").lower() == "true"
ALLOWED_MODELS = ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"]
DEFAULTS = {"chunk_size": 1000, "chunk_overlap": 150}

STATE = {
    "store": None, "chunks": [], "bm25": None,
    "settings": dict(DEFAULTS), "files": {},          # files: name -> {"pages": n, "chunks": n}
    "reranker": None, "reranker_status": "off",
}


# ---------- Helpers ----------
def get_embeddings():
    return OpenAIEmbeddings(model=EMBED_MODEL)


def tokenize(text):
    return [t for t in "".join(c.lower() if c.isalnum() else " " for c in text).split() if t]


def pdf_files():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return sorted(DATA_DIR.glob("*.pdf"))


def clear_index():
    STATE.update(store=None, chunks=[], bm25=None, files={})
    if INDEX_DIR.exists():
        shutil.rmtree(INDEX_DIR)


# ---------- Indexing ----------
def build_index(chunk_size, chunk_overlap):
    pdfs = pdf_files()
    if not pdfs:
        clear_index()
        STATE["settings"] = {"chunk_size": chunk_size, "chunk_overlap": chunk_overlap}
        return

    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunks, files = [], {}
    for pdf in pdfs:
        pages = [p for p in PyPDFLoader(str(pdf)).load() if p.page_content.strip()]
        for p in pages:
            p.metadata = {"source": pdf.name, "page": p.metadata.get("page", 0) + 1}
        file_chunks = splitter.split_documents(pages)
        files[pdf.name] = {"pages": len(pages), "chunks": len(file_chunks)}
        chunks.extend(file_chunks)

    if not chunks:
        clear_index()
        raise HTTPException(400, "No text found in the PDFs. Scanned PDFs need OCR first.")

    for i, c in enumerate(chunks):
        c.metadata["chunk_id"] = i

    store = FAISS.from_documents(chunks, get_embeddings())
    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    store.save_local(str(INDEX_DIR))
    (INDEX_DIR / "chunks.json").write_text(
        json.dumps([{"page_content": c.page_content, "metadata": c.metadata} for c in chunks])
    )
    settings = {"chunk_size": chunk_size, "chunk_overlap": chunk_overlap}
    (INDEX_DIR / "meta.json").write_text(json.dumps({"settings": settings, "files": files}))
    _activate(store, chunks, settings, files)
    print(f"Indexed {len(chunks)} chunks from {len(pdfs)} PDF(s) with {settings}")


def load_saved_index():
    """On startup: reuse the saved index if it matches the PDFs on disk.

    It never embeds anything at startup (no OpenAI call), so the API always starts,
    even with a wrong key or no internet. New or changed PDFs show up in the UI as
    "uploaded, not indexed" until you click Build index.
    """
    meta_file = INDEX_DIR / "meta.json"
    on_disk = sorted(p.name for p in pdf_files())
    try:
        if meta_file.exists():
            meta = json.loads(meta_file.read_text())
            STATE["settings"] = meta["settings"]
            if sorted(meta["files"]) == on_disk:
                store = FAISS.load_local(str(INDEX_DIR), get_embeddings(), allow_dangerous_deserialization=True)
                chunks = [Document(**d) for d in json.loads((INDEX_DIR / "chunks.json").read_text())]
                _activate(store, chunks, meta["settings"], meta["files"])
                print(f"Loaded saved index: {len(chunks)} chunks")
                return
    except Exception as exc:  # corrupt or half-written index: start empty instead of crashing
        print(f"Could not load the saved index, starting empty: {exc}")
    if on_disk:
        print(f"{len(on_disk)} PDF(s) waiting to be indexed: click 'Build index' in the UI")


def _activate(store, chunks, settings, files):
    STATE.update(
        store=store, chunks=chunks, settings=settings, files=files,
        bm25=BM25Okapi([tokenize(c.page_content) for c in chunks]),
    )


# ---------- Reranker ----------
def load_reranker():
    if not USE_RERANKER:
        STATE.update(reranker=None, reranker_status="off")
        return
    try:
        from flashrank import Ranker

        STATE["reranker"] = Ranker(model_name=RERANK_MODEL, cache_dir=os.getenv("RERANK_CACHE", "models"))
        STATE["reranker_status"] = f"on ({RERANK_MODEL})"
        print(f"Reranker loaded: {RERANK_MODEL}")
    except Exception as exc:
        STATE.update(reranker=None, reranker_status=f"unavailable ({exc.__class__.__name__})")
        print(f"Reranker not available, using RRF order instead: {exc}")


def rerank(question, docs):
    from flashrank import RerankRequest

    passages = [{"id": i, "text": d.page_content} for i, d in enumerate(docs)]
    results = STATE["reranker"].rerank(RerankRequest(query=question, passages=passages))
    return [(docs[r["id"]], float(r["score"])) for r in results]


# ---------- Retrieval: vector + BM25 -> RRF -> rerank ----------
def retrieve(question, k, candidates, use_rerank):
    n = min(max(candidates, k), len(STATE["chunks"]))

    vector_ids = [d.metadata["chunk_id"] for d in STATE["store"].similarity_search(question, k=n)]

    scores = STATE["bm25"].get_scores(tokenize(question))
    bm25_ids = [i for i in sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:n]
                if scores[i] > 0]

    fused = {}
    for ranking in (vector_ids, bm25_ids):
        for rank, cid in enumerate(ranking, start=1):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (60 + rank)
    candidate_ids = sorted(fused, key=fused.get, reverse=True)[:n]
    cands = [STATE["chunks"][cid] for cid in candidate_ids]

    rerank_scores = {}
    reranked = use_rerank and STATE["reranker"] is not None
    if reranked:
        ranked = rerank(question, cands)
        rerank_scores = {d.metadata["chunk_id"]: s for d, s in ranked}
        final = [d for d, _ in ranked[:k]]
    else:
        final = cands[:k]

    final_ids = [d.metadata["chunk_id"] for d in final]
    trace = [
        {
            "file": STATE["chunks"][cid].metadata["source"],
            "page": STATE["chunks"][cid].metadata["page"],
            "preview": STATE["chunks"][cid].page_content[:90].replace("\n", " "),
            "vector_rank": vector_ids.index(cid) + 1 if cid in vector_ids else None,
            "bm25_rank": bm25_ids.index(cid) + 1 if cid in bm25_ids else None,
            "rrf_rank": candidate_ids.index(cid) + 1,
            "rerank_score": round(rerank_scores[cid], 4) if cid in rerank_scores else None,
            "final_rank": final_ids.index(cid) + 1 if cid in final_ids else None,
        }
        for cid in candidate_ids
    ]
    trace.sort(key=lambda t: (t["final_rank"] is None, t["final_rank"] or 0, t["rrf_rank"]))
    return final, trace, reranked


# ---------- Answering ----------
PROMPT = ChatPromptTemplate.from_template(
    """You are a helpful assistant answering questions about the user's documents.
Use ONLY the numbered context passages below. Cite them like [1] or [2][3].
If passages from different files disagree, say so and show both sides.
If the answer is not in the context, say: "I couldn't find this in the uploaded documents."
Use short bullet points when listing several items.

Context:
{context}

Question: {question}
Answer:"""
)


def answer(question, docs, model, temperature):
    context = "\n\n".join(
        f"[{i}] ({d.metadata['source']}, page {d.metadata['page']})\n{d.page_content}"
        for i, d in enumerate(docs, start=1)
    )
    chain = PROMPT | ChatOpenAI(model=model, temperature=temperature) | StrOutputParser()
    return chain.invoke({"context": context, "question": question})


# ---------- API models ----------
class IndexRequest(BaseModel):
    chunk_size: int = Field(ge=100, le=4000)
    chunk_overlap: int = Field(ge=0, le=1000)

    @model_validator(mode="after")
    def overlap_smaller(self):
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return self


class AskRequest(BaseModel):
    question: str = Field(min_length=3)
    k: int = Field(default=4, ge=1, le=20)
    candidates: int = Field(default=10, ge=1, le=50)
    temperature: float = Field(default=0.0, ge=0.0, le=1.5)
    use_rerank: bool = True
    model: str = "gpt-4o-mini"


# ---------- API ----------
@asynccontextmanager
async def lifespan(_app: FastAPI):
    load_saved_index()
    load_reranker()
    yield


app = FastAPI(title="General RAG API", version="2.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok", "indexed": STATE["store"] is not None}


@app.get("/stats")
def stats():
    on_disk = sorted(p.name for p in pdf_files())
    return {
        "files": STATE["files"],
        "pending_files": [f for f in on_disk if f not in STATE["files"]],
        "chunks": len(STATE["chunks"]),
        "settings": STATE["settings"],
        "reranker": STATE["reranker_status"],
        "models": ALLOWED_MODELS,
    }


@app.post("/upload")
def upload(files: list[UploadFile] = File(...)):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    saved = []
    for f in files:
        if not f.filename.lower().endswith(".pdf"):
            raise HTTPException(400, f"{f.filename} is not a PDF.")
        with open(DATA_DIR / Path(f.filename).name, "wb") as out:
            shutil.copyfileobj(f.file, out)
        saved.append(Path(f.filename).name)
    return {"saved": saved, "message": "Uploaded. Click 'Build index' to include them."}


@app.post("/index")
def index(req: IndexRequest):
    try:
        build_index(req.chunk_size, req.chunk_overlap)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, f"Indexing failed: {exc}") from exc
    return stats()


@app.delete("/documents/{name}")
def delete_document(name: str):
    path = DATA_DIR / Path(name).name
    if not path.exists():
        raise HTTPException(404, f"{name} not found.")
    path.unlink()
    build_index(**STATE["settings"])
    return stats()


@app.delete("/documents")
def delete_all():
    for p in pdf_files():
        p.unlink()
    clear_index()
    return stats()


@app.post("/search")
def search(req: AskRequest):
    if STATE["store"] is None:
        raise HTTPException(400, "No index yet. Upload PDFs and build the index first.")
    _, trace, reranked = retrieve(req.question, req.k, req.candidates, req.use_rerank)
    return {"trace": trace, "reranked": reranked}


@app.post("/ask")
def ask(req: AskRequest):
    if STATE["store"] is None:
        raise HTTPException(400, "No index yet. Upload PDFs and build the index first.")
    if req.model not in ALLOWED_MODELS:
        raise HTTPException(400, f"Model must be one of {ALLOWED_MODELS}")
    docs, trace, reranked = retrieve(req.question, req.k, req.candidates, req.use_rerank)
    try:
        text = answer(req.question, docs, req.model, req.temperature)
    except Exception as exc:
        raise HTTPException(502, f"LLM call failed: {exc}") from exc

    sources = []
    for d in docs:
        ref = {"file": d.metadata["source"], "page": d.metadata["page"]}
        if ref not in sources:
            sources.append(ref)
    return {
        "answer": text,
        "sources": sources,
        "chunks": [{"file": d.metadata["source"], "page": d.metadata["page"], "text": d.page_content}
                   for d in docs],
        "trace": trace,
        "reranked": reranked,
        "used": {"k": req.k, "candidates": req.candidates, "temperature": req.temperature,
                 "model": req.model, **STATE["settings"]},
    }