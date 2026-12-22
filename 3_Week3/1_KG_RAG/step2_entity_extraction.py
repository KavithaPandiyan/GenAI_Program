"""STEP 2 - ENTITY EXTRACTION
The LLM reads each scheme document and lists the entities in it, each with a type
(Crop, Beneficiary, Item...), plus the scheme's own details (benefits, eligibility, how to apply).

    python step2_entity_extraction.py            # only new documents go to the LLM
    python step2_entity_extraction.py --refresh  # extract every document again

Input: data/documents.json   Output: data/entities.json (also acts as a cache, so re-runs are free)
"""
import argparse
import json
from typing import Literal, get_args

from pydantic import BaseModel, Field

from common import DATA, LINKS, BenefitType, get_llm
from step1_document_loader import load_documents

ENTITIES_FILE = DATA / "entities.json"
BENEFIT_TYPES = list(get_args(BenefitType))

EntityType = Literal["Department", "Beneficiary", "Crop", "Item", "BenefitType", "Office", "Funding"]


class Entity(BaseModel):
    name: str = Field(description="Short, general name, e.g. 'Paddy', 'Small and marginal farmers', 'Gypsum'.")
    type: EntityType


class SchemeExtraction(BaseModel):
    summary: str = Field(description="One or two plain sentences: what the scheme gives and to whom.")
    benefits: list[str] = Field(description="Concrete benefits with amounts or percentages exactly as stated.")
    eligibility: list[str] = Field(description="Eligibility conditions, short.")
    how_to_apply: list[str] = Field(description="Steps or documents needed to apply, short.")
    entities: list[Entity] = Field(description="Every entity of the allowed types mentioned on the page.")


SYSTEM = f"""You extract entities from ONE Tamil Nadu government scheme page.

Entity types:
- Department: the department that runs the scheme
- Beneficiary: who can benefit (e.g. Small and marginal farmers, SC/ST farmers, Women farmers, Micro enterprises)
- Crop: crops covered, single common names (Paddy, Groundnut, Black gram); use 'Pulses' or 'Oilseeds' only if the page does
- Item: physical things given (Gypsum, Certified seeds, Sprayer)
- BenefitType: kind of benefit, ONLY one of: {", ".join(BENEFIT_TYPES)}
- Office: office or officer to contact (e.g. Assistant Director of Agriculture)
- Funding: Central, State, or Central and State

Rules:
- Use only what the text says. Never guess or add outside knowledge.
- Leave lists empty when the page does not state something. Never output placeholder names
  such as "none", "N/A", "not stated" or "(none yet)".
- When a name below already exists with the same meaning, reuse that exact name.

Names already extracted:
{{known}}"""

HUMAN = "Scheme: {scheme}\nURL: {url}\n\nPage text:\n{text}"


def known_names(results: dict) -> str:
    by_type: dict[str, set] = {t: set() for t in LINKS if t != "BenefitType"}
    for r in results.values():
        for e in r["entities"]:
            if e["type"] in by_type:
                by_type[e["type"]].add(e["name"])
    lines = [f"{t}: {'; '.join(sorted(v)[:120])}" for t, v in by_type.items() if v]
    return "\n".join(lines) or "Nothing yet - this is the first scheme."


def extract(refresh: bool = False, llm=None) -> dict:
    docs = load_documents()
    results = {} if refresh or not ENTITIES_FILE.exists() else json.loads(ENTITIES_FILE.read_text(encoding="utf-8"))
    extractor = None
    for i, doc in enumerate(docs, 1):
        meta = doc.metadata
        if meta["url"] in results:
            print(f"[{i}/{len(docs)}] {meta['scheme'][:60]}  (cached)")
            continue
        extractor = extractor or (llm or get_llm()).with_structured_output(SchemeExtraction)
        out = extractor.invoke([
            ("system", SYSTEM.format(known=known_names(results))),
            ("human", HUMAN.format(scheme=meta["scheme"], url=meta["url"], text=doc.page_content)),
        ])
        results[meta["url"]] = {"scheme": meta["scheme"], "url": meta["url"], "text": doc.page_content,
                                **out.model_dump()}
        ENTITIES_FILE.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        types = ", ".join(sorted({e.type for e in out.entities}))
        print(f"[{i}/{len(docs)}] {meta['scheme'][:60]}  -> {len(out.entities)} entities ({types})")

    print(f"Saved entities for {len(results)} schemes to {ENTITIES_FILE}")
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true", help="send every document to the LLM again")
    extract(ap.parse_args().refresh)