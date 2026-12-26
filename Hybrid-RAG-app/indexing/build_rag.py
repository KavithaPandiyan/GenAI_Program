"""Step 5a: schemes.md -> chunks -> embeddings -> FAISS vector DB.

    python -m indexing.build_rag
"""
import json
import re
import sys

import faiss

import config
from rag.embed import embed

FACTS = ("Level", "Region", "Category", "Source")


def read_schemes(text):
    """Cut schemes.md at every '## ' title."""
    schemes = []
    for block in re.split(r"^## ", text, flags=re.M)[1:]:
        title, *lines = [line.strip() for line in block.splitlines() if line.strip()]
        facts, body = {}, []
        for line in lines:
            match = re.match(r"- (\w+): (.*)", line)
            if match and match[1] in FACTS and match[1] not in facts:
                facts[match[1]] = match[2]
            else:
                body.append(line)
        schemes.append({"title": title, "facts": facts, "body": body})
    return schemes


def split_long(line):
    """A very long list line is cut at ';' so that one chunk does not become too big."""
    if len(line) <= config.CHUNK_SIZE:
        return [line]
    parts, current = [], ""
    for item in re.split(r"(?<=;) | \| ", line):
        if current and len(current) + len(item) > config.CHUNK_SIZE:
            parts.append(current)
            current = ""
        current = f"{current} {item}".strip()
    return parts + [current]


def join_officers(body):
    """All officers of a scheme go on one line, so a chunk never holds only some of them."""
    label = "- Officer to be contacted: "
    officers = [line[len(label):] for line in body if line.startswith(label)]
    others = [line for line in body if not line.startswith(label)]
    return others + ([label + "; ".join(officers)] if officers else [])


def make_chunks(schemes):
    """Every chunk starts with its scheme title and region, so it makes sense alone."""
    chunks = []
    for scheme in schemes:
        groups, size = [[]], 0
        for line in (part for full in join_officers(scheme["body"]) for part in split_long(full)):
            if groups[-1] and size + len(line) > config.CHUNK_SIZE:
                groups.append([])
                size = 0
            groups[-1].append(line)
            size += len(line)
        for number, group in enumerate(groups, 1):
            head = f"Scheme: {scheme['title']}\nCategory: {scheme['facts']['Category']}"
            chunks.append({
                "id": len(chunks), "scheme": scheme["title"],
                "region": scheme["facts"]["Region"], "part": f"{number}/{len(groups)}",
                "source": scheme["facts"]["Source"], "text": head + "\n" + "\n".join(group),
            })
    return chunks


def main():
    if not config.SCHEMES_MD.exists():
        sys.exit("data/schemes.md is missing. Run data_prep\\scrape.py first.")
    schemes = read_schemes(config.SCHEMES_MD.read_text(encoding="utf-8"))
    chunks = make_chunks(schemes)
    print(f"Schemes : {len(schemes)}")
    print(f"Chunks  : {len(chunks)} (longest {max(len(c['text']) for c in chunks)} characters)")

    vectors = embed([c["text"] for c in chunks])
    index = faiss.IndexFlatIP(vectors.shape[1])      # cosine similarity
    index.add(vectors)

    config.FAISS_FILE.parent.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(config.FAISS_FILE))
    config.CHUNKS_JSON.write_text(json.dumps(chunks, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Vectors : {index.ntotal} x {index.d} saved in data/vector_db")
    print("Done. Next: python -m rag.retriever \"your question\"")


if __name__ == "__main__":
    main()
