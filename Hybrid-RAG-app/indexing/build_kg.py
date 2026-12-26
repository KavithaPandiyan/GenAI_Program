"""Step 6a: schemes.md -> entities and relationships -> knowledge graph (NetworkX).

    python -m indexing.build_kg             uses saved entities if the text has not changed
    python -m indexing.build_kg --refresh   asks the LLM again for every scheme

Region, category, officers and how-to-apply are read directly from the Markdown.
The LLM finds the rest: benefits, items, groups, eligibility, organisations, districts.
"""
import hashlib
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

import networkx as nx
from pydantic import BaseModel, Field

import config
from indexing.build_rag import read_schemes
from rag.llm import ask_json

GROUPS = Literal["All farmers", "Small and marginal farmers", "Women farmers",
                 "SC/ST farmers", "Women self help groups"]


class Benefit(BaseModel):
    item: str = Field(description="What the money or help is for, 1 to 6 words, e.g. 'Conoweeder'")
    amount: str = Field(description="Amount, rate or limit exactly as written. Empty if none is written")
    condition: str = Field(description="Who or what this amount applies to, e.g. 'SC/ST farmers, below 5 HP'. Empty if none")


class SchemeFacts(BaseModel):
    benefits: list[Benefit]
    items: list[str] = Field(description="Machines, seeds, inputs, works or loans covered. Singular, 1 to 4 words each")
    groups: list[GROUPS] = Field(description="Groups that can benefit or get preference, only if written")
    eligibility: list[str] = Field(description="Each eligibility rule as one short sentence")
    organisations: list[str] = Field(description="Departments, agencies or banks that run or fund it. Not officers")
    districts: list[str] = Field(description="Districts named as covered. Not districts named after 'except'")
    excluded_districts: list[str] = Field(description="Districts named after 'except'")


PROMPT = """You extract facts for a knowledge graph from ONE Indian agriculture scheme.
Rules:
- Use only what is written. Never guess. If something is not written, return an empty list or empty text.
- Copy every amount and percentage exactly, with its limit (for example "or 50% cost whichever is less").
- Make one benefit for each different amount. If amounts differ by group or size, say so in condition.
- Use short, common names for items: "Conoweeder", "Power Tiller", "Storage Bin"."""


def clean(name):
    name = re.sub(r"\s+", " ", name).strip(" .,;:")
    return config.ALIASES.get(name.lower(), name)


def officers_of(body):
    """'A / B at the Block Level' becomes 'A (Block Level)' and 'B (Block Level)'."""
    found = []
    for line in body:
        match = re.match(r"- Officer to be \w+: (.*)", line)
        if not match:
            continue
        text = re.sub(r"\.\s*Phone", ", Phone", match[1])
        for part in re.split(r";|\.\s+(?=[A-Z])", text):
            level = re.search(r"(?:,? at the | ?,? ?AED in (?:the )?)(Village|Block|District|Revenue Division|Region)\b.*", part)
            names = part[:level.start()] if level else part
            for name in (names.split("/") if level else [names]):
                name = re.sub(r"^The ", "", clean(name)).replace("officer", "Officer").replace("seed O", "Seed O")
                if name:
                    unit = ", AED" if level and "AED" in level[0] else ""
                    found.append(f"{name}{unit} ({level[1]})" if level else name)
    return list(dict.fromkeys(found))


def extract(schemes, refresh):
    """Ask the LLM about every scheme that is new or has changed."""
    saved = {}
    if config.ENTITIES_JSON.exists() and not refresh:
        saved = json.loads(config.ENTITIES_JSON.read_text(encoding="utf-8"))

    def one(scheme):
        text = scheme["title"] + "\n" + "\n".join(scheme["body"])
        key = hashlib.md5((PROMPT + config.OPENAI_MODEL + text).encode()).hexdigest()
        if saved.get(scheme["title"], {}).get("key") != key:
            print(f"  reading: {scheme['title']}\n", end="")
            facts = ask_json(PROMPT, text, SchemeFacts).model_dump()
            saved[scheme["title"]] = {"key": key, "facts": facts}
        return SchemeFacts(**saved[scheme["title"]]["facts"])

    with ThreadPoolExecutor(4) as pool:
        facts = list(pool.map(one, schemes))
    config.ENTITIES_JSON.write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")
    return facts


def wrong_numbers(benefit, text):
    """Numbers in a benefit that are not in the scheme text, so the LLM made them up."""
    numbers = lambda t: set(re.findall(r"\d+(?:\.\d+)?", t.replace(",", "")))
    return numbers(benefit.amount + " " + benefit.condition) - numbers(text)


def build(schemes, all_facts):
    graph, dropped = nx.MultiDiGraph(), []

    def link(scheme, relation, kind, name, **extra):
        name = clean(name)
        if not name:
            return None
        node = f"{kind}:{name.lower()}"
        if node not in graph:
            graph.add_node(node, kind=kind, name=name, **extra)
        if not graph.has_edge(scheme, node, relation):
            graph.add_edge(scheme, node, key=relation)
        return node

    for scheme, facts in zip(schemes, all_facts):
        title, info, body = scheme["title"], scheme["facts"], scheme["body"]
        me = f"Scheme:{title.lower()}"
        graph.add_node(me, kind="Scheme", name=title, region=info["Region"], source=info["Source"])
        link(me, "IN_REGION", "Region", info["Region"])
        link(me, "HAS_CATEGORY", "Category", info["Category"])
        for officer in officers_of(body):
            link(me, "CONTACT_OFFICER", "Officer", officer)
        for line in body:
            how = re.match(r"- How [Tt]o (?:Avail|Apply): (.+)", line)
            if how:
                link(me, "HOW_TO_APPLY", "HowToApply", how[1])

        for b in facts.benefits:
            if wrong_numbers(b, title + " ".join(body)):
                dropped.append(f"{title}: {b.item} - {b.amount}")
                continue
            label = b.item + (f": {b.amount}" if b.amount else "") + (f" [{b.condition}]" if b.condition else "")
            node = link(me, "GIVES_BENEFIT", "Benefit", label)
            item = link(me, "COVERS_ITEM", "Item", b.item)
            if node and item and not graph.has_edge(node, item, "FOR_ITEM"):
                graph.add_edge(node, item, key="FOR_ITEM")
        for relation, kind, names in (
                ("COVERS_ITEM", "Item", facts.items), ("FOR_GROUP", "Group", facts.groups),
                ("HAS_ELIGIBILITY", "Eligibility", facts.eligibility),
                # officers are already linked with CONTACT_OFFICER
                ("RUN_BY", "Organisation", [o for o in facts.organisations if not re.search(
                    r"\b(officer|director|engineer)s?\b", o, re.I)]),
                ("OPERATES_IN", "District", facts.districts),
                ("NOT_IN", "District", facts.excluded_districts)):
            for name in names:
                link(me, relation, kind, name)
    return graph, dropped


def main():
    schemes = read_schemes(config.SCHEMES_MD.read_text(encoding="utf-8"))
    print(f"Schemes : {len(schemes)}")
    graph, dropped = build(schemes, extract(schemes, "--refresh" in sys.argv))
    config.GRAPH_JSON.write_text(
        json.dumps(nx.node_link_data(graph, edges="edges"), indent=1, ensure_ascii=False), encoding="utf-8")

    print(f"\nNodes   : {graph.number_of_nodes()}")
    for kind, count in Counter(k for _, k in graph.nodes(data="kind")).most_common():
        print(f"  {kind:<14}{count}")
    print(f"Edges   : {graph.number_of_edges()}")
    for relation, count in Counter(k for *_, k in graph.edges(keys=True)).most_common():
        print(f"  {relation:<16}{count}")
    none = [d["name"] for n, d in graph.nodes(data=True) if d["kind"] == "Scheme"
            and not any(k == "GIVES_BENEFIT" for *_, k in graph.out_edges(n, keys=True))]
    print(f"Amounts not on the page (dropped): {len(dropped) or 'none'}")
    for line in dropped:
        print("  ", line)
    print(f"Schemes with no benefit found: {len(none) or 'none'}")
    for name in none:
        print("  ", name)
    print("Saved data/graph.json. Next: python -m rag.kg_retriever \"your question\"")


if __name__ == "__main__":
    main()
