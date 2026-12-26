"""Step 6b: find facts in the knowledge graph.

    python -m rag.kg_retriever "Which schemes cover conoweeder?"

1. Find the schemes and entities that the question names.
2. Follow their edges, and return each edge as a short fact.
"""
import json
import re
import sys
from functools import lru_cache

import networkx as nx
from langsmith import traceable

import config
from rag.retriever import words

# Words in almost every scheme: they do not help to find the right one
COMMON = set("farmer paddy rice subsidy programme agriculture agricultural development management tamil nadu "
             "kerala karnataka central state district government department available give all provide "
             "benefit eligible contact officer apply level help cost money system "
             "supply distribution purchase new old".split())
# What the question asks for -> which edges to show
INTENTS = [
    (r"contact|whom|officer|approach|apply|avail(?!able)|where", {"CONTACT_OFFICER", "HOW_TO_APPLY"}),
    (r"eligib|who can|qualif|condition|criteria", {"HAS_ELIGIBILITY", "FOR_GROUP", "OPERATES_IN", "NOT_IN"}),
    (r"subsid|benefit|amount|how much|incentive|grant|cost|rate|price|loan|limit|rent|hire", {"GIVES_BENEFIT"}),
    (r"district", {"OPERATES_IN", "NOT_IN"}),
    (r"run by|fund|sponsor|department|agency", {"RUN_BY"}),
]
SEARCHED = {"Item", "Group", "Officer", "Organisation", "District"}
MAX_FACTS = 40


@lru_cache
def load():
    if not config.GRAPH_JSON.exists():
        sys.exit("No graph yet. Run: python -m indexing.build_kg")
    return nx.node_link_graph(json.loads(config.GRAPH_JSON.read_text(encoding="utf-8")), edges="edges")


def key_words(text):
    return {w for w in words(text) if w not in COMMON and not w.isdigit()}


def match(question):
    """Nodes named in the question, best first."""
    for spelling, name in config.ALIASES.items():
        question = re.sub(rf"\b{spelling}\b", name, question, flags=re.I)
    asked, graph, found = key_words(question), load(), []
    for node, data in graph.nodes(data=True):
        if data["kind"] != "Scheme" and data["kind"] not in SEARCHED:
            continue
        name = data["name"]
        if data["kind"] == "Scheme":
            name = name.rsplit(" (", 1)[0]                       # without the region
            short = {w.lower() for w in re.findall(r"\b[A-Z]{3,}\b", name)}
            if short & set(re.findall(r"\w+", question.lower())):
                found.append((1.0, node))
                continue
        elif data["kind"] == "Officer":
            name = re.split(r" \(|,", name)[0]
        mine = key_words(name)
        share = len(mine & asked) / len(mine) if mine else 0
        if share >= 0.5:
            found.append((share, node))
    # a scheme named in full: the other partial matches are only noise
    exact = [f for f in found if f[0] == 1 and graph.nodes[f[1]]["kind"] == "Scheme"]
    if exact:
        return [node for _, node in exact]
    # otherwise keep the best match of each kind ("Joint Director", not also "Assistant Director")
    best = {}
    for share, node in found:
        kind = graph.nodes[node]["kind"]
        best[kind] = max(best.get(kind, 0), share)
    found = [f for f in found if f[0] == best[graph.nodes[f[1]]["kind"]]]
    return [node for _, node in sorted(found, key=lambda f: -f[0])]


def must_cover(graph, nodes, allowed, wants_amount):
    """Schemes that a complete answer has to name. "Conoweeder" -> every scheme that covers it.
    With two kinds in the question (pumpset + SC/ST farmers), only the schemes linked to both."""
    if any(graph.nodes[n]["kind"] == "Scheme" and len(nodes) == 1 for n in nodes):
        return [graph.nodes[nodes[0]]["name"]]
    linked = {}
    for n in nodes:
        kind = graph.nodes[n]["kind"]
        if kind in SEARCHED:
            linked.setdefault(kind, set()).update(
                s for s, _, r in graph.in_edges(n, keys=True)
                if graph.nodes[s]["kind"] == "Scheme" and r != "NOT_IN" and allowed(s))
    # "seed subsidy": also every scheme with a benefit about seeds, such as "Hybrid rice seeds: Rs.2000"
    if wants_amount and "Item" in linked:
        items = [key_words(graph.nodes[n]["name"]) for n in nodes if graph.nodes[n]["kind"] == "Item"]
        linked["Item"] |= {s for s, b, r in graph.edges(keys=True) if r == "GIVES_BENEFIT" and allowed(s)
                           and any(item and item <= key_words(graph.nodes[b]["name"]) for item in items)}
    both = set.intersection(*linked.values()) if linked else set()
    return sorted(graph.nodes[s]["name"] for s in both)


@traceable(run_type="retriever", name="kg_retrieve")
def retrieve(question, regions=None):
    graph, regions = load(), regions or config.DEFAULT_REGIONS
    wanted = set().union(*(edges for pattern, edges in INTENTS if re.search(pattern, question.lower())))
    allowed = lambda n: graph.nodes[n].get("region") in regions
    nodes = match(question)
    facts = []

    def add(scheme, relation, node):
        fact = {"scheme": graph.nodes[scheme]["name"], "relation": relation,
                "value": graph.nodes[node]["name"], "source": graph.nodes[scheme]["source"]}
        if fact not in facts:
            facts.append(fact)

    # schemes named in the question
    for scheme in (n for n in nodes if graph.nodes[n]["kind"] == "Scheme" and allowed(n)):
        edges = [(r, v) for _, v, r in graph.out_edges(scheme, keys=True)]
        chosen = [e for e in edges if e[0] in wanted] or [
            e for e in edges if e[0] not in ("IN_REGION", "HAS_CATEGORY", "COVERS_ITEM")]
        for relation, node in chosen:
            add(scheme, relation, node)

    # items, groups, officers, districts named in the question -> every scheme linked to them
    for entity in (n for n in nodes if graph.nodes[n]["kind"] != "Scheme"):
        for scheme, _, relation in graph.in_edges(entity, keys=True):
            if graph.nodes[scheme]["kind"] != "Scheme" or not allowed(scheme):
                continue
            add(scheme, relation, entity)
            mine = key_words(graph.nodes[entity]["name"])
            for _, node, r in graph.out_edges(scheme, keys=True):
                about_item = r == "GIVES_BENEFIT" and mine & key_words(graph.nodes[node]["name"])
                if about_item or (r in wanted and r != "GIVES_BENEFIT" and graph.nodes[entity]["kind"] == "Item"):
                    add(scheme, r, node)
    return {"facts": facts[:MAX_FACTS], "matched": [graph.nodes[n]["name"] for n in nodes],
            "must": must_cover(graph, nodes, allowed, "GIVES_BENEFIT" in wanted)}


def as_text(facts):
    """The facts as lines for the LLM."""
    return "\n".join(f"{f['scheme']} -[{f['relation']}]-> {f['value']}" for f in facts)


def main():
    question = " ".join(sys.argv[1:]) or "Which schemes cover conoweeder?"
    result = retrieve(question)
    print(f"Question: {question}\n")
    print("Matched :", "; ".join(result["matched"][:8]) or "nothing in the graph")
    print(f"Facts   : {len(result['facts'])}\n")
    print(as_text(result["facts"]))


if __name__ == "__main__":
    main()
