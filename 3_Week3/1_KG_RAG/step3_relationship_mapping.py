"""STEP 3 - RELATIONSHIP MAPPING
Turns the extracted entities into graph triples:   (Scheme) -[RELATIONSHIP]-> (Entity)

It also does ENTITY RESOLUTION, so the same thing becomes one node:
  - 'Black Gram', 'black-gram'      -> same key 'black gram'
  - 'Certified seed' / 'Certified seeds' -> merged (plural)
  - your own synonyms in data/aliases.json, e.g. {"Crop": {"Paddy": ["Rice", "Nel"]}}
  - BenefitType values outside the fixed list become 'Other'

    python step3_relationship_mapping.py

Input: data/documents.json + data/entities.json
Output: data/schemes.csv (scheme nodes + properties) and data/relationships.csv (triples).
Open both in Excel to check the graph before loading it.
"""
import csv
import json
from collections import Counter, defaultdict

from common import DATA, LINKS, norm
from step1_document_loader import load_documents
from step2_entity_extraction import BENEFIT_TYPES, ENTITIES_FILE

ALIASES_FILE = DATA / "aliases.json"
SCHEMES_CSV = DATA / "schemes.csv"
RELS_CSV = DATA / "relationships.csv"
LIST_PROPS = ["benefits", "eligibility", "how_to_apply"]
# Placeholder values the LLM sometimes returns instead of leaving a list empty
JUNK_NAMES = {"none", "none yet", "nil", "na", "n a", "not stated", "not mentioned", "not specified",
              "not applicable", "unknown", "nothing yet this is the first scheme"}


def load_aliases() -> dict[str, dict[str, str]]:
    """{type: {variant_key: canonical name}}"""
    if not ALIASES_FILE.exists():
        DATA.mkdir(exist_ok=True)
        ALIASES_FILE.write_text(json.dumps({"Crop": {"Paddy": ["Rice"]}}, indent=2), encoding="utf-8")
    raw = json.loads(ALIASES_FILE.read_text(encoding="utf-8"))
    return {t: {norm(v): canon for canon, variants in m.items() for v in [canon, *variants]} for t, m in raw.items()}


def resolve(extractions: list[dict]) -> tuple[dict, Counter]:
    """Decide one canonical name for every (type, key). Returns {(type, raw key): canonical name}."""
    aliases = load_aliases()
    seen: dict[str, Counter] = defaultdict(Counter)  # type -> Counter of raw names
    for ex in extractions:
        for e in ex["entities"]:
            if e["type"] in LINKS and norm(e["name"]) and norm(e["name"]) not in JUNK_NAMES:
                seen[e["type"]][e["name"].strip()] += 1

    mapping, merges = {}, Counter()
    for etype, names in seen.items():
        groups: dict[str, Counter] = defaultdict(Counter)
        keys = {norm(n) for n in names}
        for name, count in names.items():
            key = norm(name)
            if key in aliases.get(etype, {}):
                key = norm(aliases[etype][key])
            elif key.endswith("s") and key[:-1] in keys:  # simple plural merge
                key = key[:-1]
            groups[key][name] += count
        for key, variants in groups.items():
            alias_canon = aliases.get(etype, {}).get(key)
            canonical = alias_canon or variants.most_common(1)[0][0]
            if etype == "BenefitType":
                canonical = next((b for b in BENEFIT_TYPES if norm(b) == norm(canonical)), "Other")
            for name in variants:
                mapping[(etype, norm(name))] = canonical
            if len(variants) > 1:
                merges[f"{etype}: {' / '.join(variants)} -> {canonical}"] += 1
    return mapping, merges


def map_relationships():
    docs = load_documents()
    cache = json.loads(ENTITIES_FILE.read_text(encoding="utf-8")) if ENTITIES_FILE.exists() else {}
    extractions = [cache[d.metadata["url"]] for d in docs if d.metadata["url"] in cache]
    if not extractions:
        raise SystemExit("No entities found. Run: python step2_entity_extraction.py")

    mapping, merges = resolve(extractions)
    triples, schemes = set(), []
    for ex in extractions:
        schemes.append({"scheme": ex["scheme"], "url": ex["url"], "summary": ex["summary"],
                        **{p: json.dumps(ex[p], ensure_ascii=False) for p in LIST_PROPS},
                        "text": ex["text"][:4000]})
        for e in ex["entities"]:
            canonical = mapping.get((e["type"], norm(e["name"])))
            if canonical:
                triples.add((ex["scheme"], LINKS[e["type"]], e["type"], canonical))

    with SCHEMES_CSV.open("w", newline="", encoding="utf-8-sig") as f:  # utf-8-sig opens cleanly in Excel
        w = csv.DictWriter(f, fieldnames=list(schemes[0]))
        w.writeheader()
        w.writerows(schemes)
    with RELS_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["scheme", "relationship", "target_type", "target"])
        w.writerows(sorted(triples))

    print(f"{len(schemes)} schemes, {len(triples)} relationships")
    for rel, n in Counter(t[1] for t in sorted(triples)).most_common():
        print(f"  {rel:<18} {n}")
    if merges:
        print("Merged names:")
        for m in merges:
            print(f"  {m}")
    print(f"Saved {SCHEMES_CSV.name} and {RELS_CSV.name}")


def read_mapped() -> tuple[list[dict], dict[str, dict[str, list[str]]]]:
    """Used by step 4: scheme rows and {scheme: {type: [names]}}."""
    if not RELS_CSV.exists():
        raise SystemExit("data/relationships.csv not found. Run: python step3_relationship_mapping.py")
    with SCHEMES_CSV.open(encoding="utf-8-sig") as f:
        schemes = list(csv.DictReader(f))
    for s in schemes:
        for p in LIST_PROPS:
            s[p] = json.loads(s[p])
    links: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    with RELS_CSV.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            links[row["scheme"]][row["target_type"]].append(row["target"])
    return schemes, links


if __name__ == "__main__":
    map_relationships()