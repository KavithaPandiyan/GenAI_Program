"""Where the graph lives. Two backends with the same methods:

    GRAPH_BACKEND=networkx  -> in-memory graph saved to data/graph.pkl (no account needed)
    GRAPH_BACKEND=neo4j     -> Neo4j Aura (cloud), using NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD
"""
import os
import pickle

import networkx as nx

from common import DATA, LINKS, norm

GRAPH_FILE = DATA / "graph.pkl"


def cypher_for(label: str) -> str:
    """The Cypher that finds schemes linked to some entities. Neo4j runs it; NetworkX does the same in Python."""
    return (f"MATCH (s:Scheme)-[:{LINKS[label]}]->(n:{label})\n"
            f"WHERE n.key IN $keys\nRETURN DISTINCT s.name")


def _link_items(names) -> list[dict]:
    items = {}
    for name in names or []:
        key = norm(name)
        if key and key not in items:
            items[key] = {"key": key, "name": str(name).strip()}
    return list(items.values())


class NetworkXStore:
    kind = "NetworkX"

    def __init__(self, path=GRAPH_FILE):
        self.path = path
        self.g = pickle.loads(path.read_bytes()) if path.exists() else nx.MultiDiGraph()
        self.queries: list[str] = []

    def clear(self):
        self.g = nx.MultiDiGraph()

    def add_scheme(self, props: dict, links: dict[str, list[str]]):
        sid = ("Scheme", norm(props["name"]))
        self.g.add_node(sid, label="Scheme", key=sid[1], **props)
        for label, names in links.items():
            for item in _link_items(names):
                nid = (label, item["key"])
                if nid not in self.g:
                    self.g.add_node(nid, label=label, **item)
                if not self.g.has_edge(sid, nid):
                    self.g.add_edge(sid, nid, key=LINKS[label], rel=LINKS[label])

    def save(self):
        DATA.mkdir(exist_ok=True)
        self.path.write_bytes(pickle.dumps(self.g))

    def names(self, label: str) -> list[str]:
        return sorted(d["name"] for _, d in self.g.nodes(data=True) if d["label"] == label)

    def schemes_linked(self, label: str, names) -> set[str]:
        keys = sorted({norm(n) for n in names if norm(n)})
        self.queries.append(f"{cypher_for(label)}\n// keys = {keys}")
        found = set()
        for key in keys:
            nid = (label, key)
            if nid in self.g:
                found |= {self.g.nodes[s]["name"] for s in self.g.predecessors(nid)}
        return found

    def scheme(self, name: str) -> dict | None:
        sid = ("Scheme", norm(name))
        if sid not in self.g:
            return None
        detail = dict(self.g.nodes[sid])
        links: dict[str, list[str]] = {}
        for _, nid in self.g.out_edges(sid):
            node = self.g.nodes[nid]
            links.setdefault(node["label"], []).append(node["name"])
        detail["links"] = {k: sorted(set(v)) for k, v in links.items()}
        return detail

    def all_schemes(self) -> list[dict]:
        return [dict(d) for _, d in self.g.nodes(data=True) if d["label"] == "Scheme"]

    def stats(self) -> dict:
        return {"schemes": len(self.all_schemes()), "nodes": self.g.number_of_nodes(),
                "relationships": self.g.number_of_edges()}

    def close(self):
        pass


class Neo4jStore:
    kind = "Neo4j"
    LABELS = ["Scheme", *LINKS]

    def __init__(self):
        from neo4j import GraphDatabase

        self.driver = GraphDatabase.driver(
            os.environ["NEO4J_URI"],
            auth=(os.getenv("NEO4J_USERNAME", "neo4j"), os.environ["NEO4J_PASSWORD"]),
        notifications_min_severity="OFF",
    )
        self.driver.verify_connectivity()
        self.database = os.getenv("NEO4J_DATABASE") or None
        self.queries: list[str] = []

    def run(self, query: str, **params):
        records, _, _ = self.driver.execute_query(query, params, database_=self.database)
        return records

    def clear(self):
        # Deletes only this project's labels, so other data in your Aura database is safe.
        self.run("MATCH (n) WHERE any(l IN labels(n) WHERE l IN $labels) DETACH DELETE n", labels=self.LABELS)
        for label in self.LABELS:
            self.run(f"CREATE CONSTRAINT {label.lower()}_key IF NOT EXISTS "
                     f"FOR (n:{label}) REQUIRE n.key IS UNIQUE")

    def add_scheme(self, props: dict, links: dict[str, list[str]]):
        key = norm(props["name"])
        self.run("MERGE (s:Scheme {key: $key}) SET s += $props", key=key, props=props)
        for label, names in links.items():
            items = _link_items(names)
            if items:  # label and relationship come from our fixed LINKS list, never from the LLM
                self.run(
                    f"MATCH (s:Scheme {{key: $key}}) UNWIND $items AS it "
                    f"MERGE (n:{label} {{key: it.key}}) ON CREATE SET n.name = it.name "
                    f"MERGE (s)-[:{LINKS[label]}]->(n)",
                    key=key, items=items,
                )

    def save(self):
        pass

    def names(self, label: str) -> list[str]:
        return [r["name"] for r in self.run(f"MATCH (n:{label}) RETURN n.name AS name ORDER BY name")]

    def schemes_linked(self, label: str, names) -> set[str]:
        keys = sorted({norm(n) for n in names if norm(n)})
        query = cypher_for(label)
        self.queries.append(f"{query}\n// keys = {keys}")
        return {r["s.name"] for r in self.run(query, keys=keys)}

    def scheme(self, name: str) -> dict | None:
        rows = self.run(
            "MATCH (s:Scheme {key: $key}) OPTIONAL MATCH (s)-[]->(n) "
            "RETURN s, collect([labels(n)[0], n.name]) AS links",
            key=norm(name),
        )
        if not rows:
            return None
        detail = dict(rows[0]["s"])
        links: dict[str, list[str]] = {}
        for label, item in rows[0]["links"]:
            if item:
                links.setdefault(label, []).append(item)
        detail["links"] = {k: sorted(set(v)) for k, v in links.items()}
        return detail

    def all_schemes(self) -> list[dict]:
        return [dict(r["s"]) for r in self.run("MATCH (s:Scheme) RETURN s")]

    def stats(self) -> dict:
        row = self.run(
            "MATCH (n) WHERE any(l IN labels(n) WHERE l IN $labels) "
            "OPTIONAL MATCH (n)-[r]->() "
            "RETURN count(DISTINCT n) AS nodes, count(r) AS rels, "
            "count(DISTINCT CASE WHEN n:Scheme THEN n END) AS schemes",
            labels=self.LABELS,
        )[0]
        return {"schemes": row["schemes"], "nodes": row["nodes"], "relationships": row["rels"]}

    def close(self):
        self.driver.close()


def get_store():
    backend = os.getenv("GRAPH_BACKEND", "networkx").strip().lower()
    return Neo4jStore() if backend == "neo4j" else NetworkXStore()
