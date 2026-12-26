"""Step 5b: vector search + BM25 -> merge -> rerank.

    python -m rag.retriever "What is the subsidy for a conoweeder?"
"""
import json
import re
import sys
from functools import lru_cache

import faiss
from flashrank import Ranker, RerankRequest
from langsmith import traceable
from rank_bm25 import BM25Okapi

import config
from rag.embed import embed

STOP = set("a an and are as at be by can do does for from get given how i in is it me my of on or "
           "the to under what when where which who will with scheme".split())


def words(text):
    """Lower-case words without common ones; 'seeds' and 'seed' become the same."""
    found = re.findall(r"[a-z0-9]+", text.lower())
    found = [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found]
    return [w for w in found if w not in STOP]


@lru_cache
def load():
    if not config.CHUNKS_JSON.exists():
        sys.exit("No index yet. Run: python -m indexing.build_rag")
    chunks = json.loads(config.CHUNKS_JSON.read_text(encoding="utf-8"))
    return chunks, faiss.read_index(str(config.FAISS_FILE)), BM25Okapi([words(c["text"]) for c in chunks])


@lru_cache
def ranker():
    return Ranker(model_name=config.RERANK_MODEL, cache_dir=str(config.MODEL_CACHE), max_length=512)


@traceable(run_type="retriever", name="vector_search")
def vector_search(question, regions):
    chunks, index, _ = load()
    scores, ids = index.search(embed([question]), len(chunks))
    hits = [(int(i), float(s)) for i, s in zip(ids[0], scores[0]) if chunks[i]["region"] in regions]
    return hits[:config.CANDIDATES]


@traceable(run_type="retriever", name="bm25_search")
def bm25_search(question, regions):
    chunks, _, bm25 = load()
    scores = bm25.get_scores(words(question))
    hits = [(i, float(s)) for i, s in enumerate(scores) if s > 0 and chunks[i]["region"] in regions]
    return sorted(hits, key=lambda h: -h[1])[:config.CANDIDATES]


def merge(*result_lists):
    """Reciprocal Rank Fusion: a chunk that ranks high in both searches comes first."""
    scores = {}
    for results in result_lists:
        for rank, (i, _) in enumerate(results, 1):
            scores[i] = scores.get(i, 0) + 1 / (60 + rank)
    return sorted(scores.items(), key=lambda h: -h[1])


@traceable(name="rerank")
def rerank(question, ids):
    chunks, *_ = load()
    passages = [{"id": i, "text": chunks[i]["text"]} for i in ids]
    ranked = ranker().rerank(RerankRequest(query=question, passages=passages))
    return [(r["id"], float(r["score"])) for r in ranked]


@traceable(run_type="chain", name="rag_retrieve")
def retrieve(question, regions=None, use_vector=True, use_bm25=True, use_rerank=True, top_k=None):
    """Returns the best chunks, plus what each stage found (for the 'How I got this' panel)."""
    regions = regions or config.DEFAULT_REGIONS
    vector = vector_search(question, regions) if use_vector else []
    keyword = bm25_search(question, regions) if use_bm25 else []
    merged = merge(vector, keyword)
    final = rerank(question, [i for i, _ in merged]) if use_rerank and merged else merged
    final = final[:top_k or config.TOP_K]
    chunks, *_ = load()
    return {"chunks": [{**chunks[i], "score": round(s, 4)} for i, s in final],
            "vector": vector, "bm25": keyword, "merged": merged}


def best_chunk(scheme, question):
    """The chunk of one scheme that shares the most words with the question."""
    chunks, *_ = load()
    asked = set(words(question))
    mine = [c for c in chunks if c["scheme"] == scheme]
    return {**max(mine, key=lambda c: len(asked & set(words(c["text"])))), "score": 0.0} if mine else None


def show(title, hits, chunks):
    print(f"\n{title}")
    for n, (i, score) in enumerate(hits[:5], 1):
        print(f"  {n}. {score:7.4f}  {chunks[i]['scheme']} [{chunks[i]['part']}]")


def main():
    question = " ".join(sys.argv[1:]) or "What is the subsidy for a conoweeder?"
    result = retrieve(question)
    chunks, *_ = load()
    print(f"Question: {question}")
    show("VECTOR SEARCH (meaning)", result["vector"], chunks)
    show("BM25 (exact words)", result["bm25"], chunks)
    show("AFTER RERANK (sent to the LLM)", [(c["id"], c["score"]) for c in result["chunks"]], chunks)
    if result["chunks"]:
        print("\n--- Best chunk ---\n" + result["chunks"][0]["text"])


if __name__ == "__main__":
    main()
