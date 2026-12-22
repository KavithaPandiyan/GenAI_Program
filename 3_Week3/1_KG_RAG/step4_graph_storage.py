"""STEP 4 - GRAPH STORAGE
Loads the mapped triples into the graph database.

    GRAPH_BACKEND=neo4j     -> Neo4j Aura (set NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD in .env)
    GRAPH_BACKEND=networkx  -> local file data/graph.pkl (no account needed)

    python step4_graph_storage.py

Input: data/schemes.csv + data/relationships.csv (from step 3)
"""
from graph_store import get_store
from step3_relationship_mapping import read_mapped


def store_graph():
    schemes, links = read_mapped()
    store = get_store()
    print(f"Writing to {store.kind}...")
    store.clear()  # rebuild from scratch so removed facts disappear too
    for row in schemes:
        props = {
            "name": row["scheme"], "url": row["url"], "summary": row["summary"],
            "benefits": row["benefits"], "eligibility": row["eligibility"],
            "how_to_apply": row["how_to_apply"], "text": row["text"],
        }
        store.add_scheme(props, dict(links.get(row["scheme"], {})))
    store.save()
    print(f"Graph stored in {store.kind}: {store.stats()}")
    if store.kind == "Neo4j":
        print("See it in the Aura console > Query:  MATCH (s:Scheme)-[r]->(n) RETURN s, r, n LIMIT 100")
    store.close()


if __name__ == "__main__":
    store_graph()
